#!/usr/bin/env python3
"""Score "take turns" ratings of feedback faces on a 1-9 scale (standard library only).

    python3 score_turns.py SUBMISSIONS_DIR ratings.csv OUT_DIR

SUBMISSIONS_DIR holds each student's session file, named C#_session_final.json, downloaded AFTER the final
"Shuffle order" (the file's order is the presentation order). These files are the answer key:
  * Face k = the k-th expression in the file (the tool shows "Face k" when presenting)
  * the intended category comes from each expression's "Intended category" field (POS / NEU / NEG);
    for older files without it, notes starting with POS / NEU / NEG are accepted.

ratings.csv, either wide (one row per rater x presenter, as on the paper sheet):
    rater, presenter, 1, 2, 3, ...
or long:
    rater, face, score            (face = C3-4: presenter C3, Face 4)
Scores are 1-9: 1 = very negative feedback, 5 = neutral, 9 = very positive feedback.
Self-ratings (rater == presenter) are ignored.

A face PASSES if at least MIN_RATERS others rated it and at least MIN_AGREEMENT of them scored it inside the band
of its intended category. Fix these constants before the ratings (pre-registration).
Writes results.csv and summary.txt.
"""
import csv, glob, json, math, os, re, sys
from collections import Counter, defaultdict

BANDS = {'NEG': (1, 3), 'NEU': (4, 6), 'POS': (7, 9)}   # score ranges that count as each category
MIN_RATERS = 3
MIN_AGREEMENT = 0.80     # 4 of 5 raters

CATS = ('NEG', 'NEU', 'POS')
ALIAS = {'POS': 'POS', 'POSITIVE': 'POS', 'NEU': 'NEU', 'NEUTRAL': 'NEU', 'NEG': 'NEG', 'NEGATIVE': 'NEG'}
FILE_RE = re.compile(r'^(C\d+)_session.*\.json$', re.I)
NOTE_RE = re.compile(r'^\s*(POS|NEU|NEG|POSITIVE|NEUTRAL|NEGATIVE)\b', re.I)


def band(score):
    for c, (lo, hi) in BANDS.items():
        if lo <= score <= hi: return c
    return None
def mean(x): return sum(x) / len(x) if x else float('nan')
def sd(x):
    if len(x) < 2: return float('nan')
    m = mean(x); return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))
def f2(v): return '' if v != v else '%.2f' % v
def fleiss(tables):
    items = [t for t in tables if sum(t.values()) >= 2]
    if not items: return float('nan')
    tot = sum(sum(t.values()) for t in items)
    p = [sum(t[c] for t in items) / tot for c in CATS]
    P = [(sum(t[c] ** 2 for c in CATS) - sum(t.values())) / (sum(t.values()) * (sum(t.values()) - 1)) for t in items]
    Pe = sum(v * v for v in p)
    return (mean(P) - Pe) / (1 - Pe) if Pe < 1 else float('nan')


def load_key(folder, problems):
    key = {}
    files = sorted(glob.glob(os.path.join(folder, '*.json')))
    if not files: sys.exit('No .json files in %s' % folder)
    for path in files:
        name = os.path.basename(path); m = FILE_RE.match(name)
        if not m: problems.append('%s: name should look like C3_session_final.json; skipped' % name); continue
        creator = m.group(1).upper()
        try: doc = json.load(open(path, encoding='utf-8'))
        except Exception as e: problems.append('%s: not valid JSON (%s); skipped' % (name, e)); continue
        counts = Counter()
        if any(k['creator'] == creator for k in key.values()):
            problems.append('%s: a second file for %s; skipped (keep one final file per student)' % (name, creator)); continue
        for i, e in enumerate(doc.get('expressions', []), 1):
            label, notes = str(e.get('label', '')), str(e.get('notes', ''))
            face = '%s-%d' % (creator, i)
            raw = str(e.get('category') or '').strip().upper()
            if not raw:
                nm = NOTE_RE.match(notes); raw = nm.group(1).upper() if nm else ''
            if raw not in ALIAS:
                problems.append('%s: Face %d ("%s") has no intended category; skipped' % (name, i, label)); continue
            cat = ALIAS[raw]; counts[cat] += 1
            key[face] = {'creator': creator, 'category': cat, 'label': label, 'notes': notes, 'file': name}
        if len(set(counts.values())) > 1:
            problems.append('%s: unequal numbers per category (%s)' % (name, ', '.join('%s %d' % (c, counts[c]) for c in CATS)))
    return key


def load_ratings(path, key, problems):
    rows = list(csv.DictReader(open(path, encoding='utf-8-sig')))
    out, seen = defaultdict(list), set()
    def add(ln, rater, face, raw):
        raw = (raw or '').strip()
        if not raw: return
        if face not in key: problems.append('line %d: unknown face %s' % (ln, face)); return
        try: s = float(raw)
        except ValueError: problems.append('line %d: %s %s score "%s" is not a number' % (ln, rater, face, raw)); return
        if not 1 <= s <= 9: problems.append('line %d: %s %s score %s outside 1-9' % (ln, rater, face, raw)); return
        if (rater, face) in seen: problems.append('line %d: duplicate rating of %s by %s; kept the first' % (ln, face, rater)); return
        seen.add((rater, face))
        if rater == key[face]['creator']: return  # self-rating ignored
        out[face].append((rater, s))
    for ln, r in enumerate(rows, start=2):
        r = {(k or '').strip().lower(): v for k, v in r.items()}
        rater = (r.get('rater') or '').strip().upper()
        if not rater: continue
        if 'face' in r:
            add(ln, rater, (r.get('face') or '').strip().upper(), r.get('score'))
        else:
            pres = (r.get('presenter') or '').strip().upper()
            for col, raw in r.items():
                if col.isdigit(): add(ln, rater, '%s-%d' % (pres, int(col)), raw)
    raters = {x for (x, _) in seen}
    for rater in sorted(raters):
        miss = [f for f in key if key[f]['creator'] != rater and (rater, f) not in seen]
        if miss: problems.append('%s: no score for %d faces (%s%s)' % (rater, len(miss), ', '.join(sorted(miss)[:6]), '...' if len(miss) > 6 else ''))
    return out, raters


def main():
    if len(sys.argv) != 4: sys.exit(__doc__)
    sub, rat, outdir = sys.argv[1:]
    os.makedirs(outdir, exist_ok=True)
    problems = []
    key = load_key(sub, problems)
    data, raters = load_ratings(rat, key, problems)
    order = sorted(key, key=lambda f: (int(key[f]['creator'][1:]), int(f.split('-')[1])))
    results, tables, conf = [], [], {c: Counter() for c in CATS}
    for f in order:
        k, rs = key[f], data.get(f, [])
        scores = [s for _, s in rs]; t = Counter(band(s) for s in scores); tables.append(t)
        for c, n in t.items(): conf[k['category']][c] += n
        n = len(scores); agree = t[k['category']] / n if n else float('nan')
        reasons = []
        if n < MIN_RATERS: reasons.append('only %d raters' % n)
        if n and agree < MIN_AGREEMENT: reasons.append('agreement %.0f%% < %.0f%%' % (100 * agree, 100 * MIN_AGREEMENT))
        results.append({'face': f, 'creator': k['creator'], 'label': k['label'], 'intended': k['category'], 'n_raters': n,
                        'mean_score': f2(mean(scores)), 'sd': f2(sd(scores)), 'n_NEG_1to3': t['NEG'], 'n_NEU_4to6': t['NEU'],
                        'n_POS_7to9': t['POS'], 'agreement': f2(agree), 'PASS': 'no' if reasons else 'yes',
                        'reasons': '; '.join(reasons), 'scores': ' '.join('%s:%g' % (r, s) for r, s in rs), 'notes': k['notes']})
    if not results: sys.exit('No faces to score.')
    with open(os.path.join(outdir, 'results.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(results[0].keys())); w.writeheader(); w.writerows(results)
    L = ['Take-turns rating results (1-9 scale)',
         'faces: %d; raters: %s; ratings used (self excluded): %d' % (len(results), ', '.join(sorted(raters)), sum(len(v) for v in data.values())),
         'bands: NEG 1-3, NEU 4-6, POS 7-9; pass = >= %d raters and >= %.0f%% inside the intended band' % (MIN_RATERS, 100 * MIN_AGREEMENT), '',
         'PASSED: %d of %d' % (sum(r['PASS'] == 'yes' for r in results), len(results))]
    for c in ('POS', 'NEU', 'NEG'):
        rc = [r for r in results if r['intended'] == c]
        ms = [float(r['mean_score']) for r in rc if r['mean_score']]
        L.append('  %s: %d of %d passed; mean score %s' % (c, sum(r['PASS'] == 'yes' for r in rc), len(rc), f2(mean(ms))))
    L += ['', 'By creator (face: mean score, pass):']
    for cr in sorted({r['creator'] for r in results}, key=lambda c: int(c[1:])):
        L.append('  %s  ' % cr + '   '.join('F%s %s %s %s' % (r['face'].split('-')[1], r['intended'], r['mean_score'] or '-', 'OK' if r['PASS'] == 'yes' else 'x')
                                         for r in results if r['creator'] == cr))
    L += ['', 'Confusion (rows = intended, columns = band of each score):', '         NEG(1-3) NEU(4-6) POS(7-9)']
    for c in CATS: L.append('  %-6s %8d %8d %8d' % (c, conf[c]['NEG'], conf[c]['NEU'], conf[c]['POS']))
    L += ['', "Fleiss' kappa on bands: %s  (< 0.40 weak, 0.40-0.60 moderate, 0.60-0.80 substantial, > 0.80 near-perfect)" % f2(fleiss(tables)),
          '', 'DATA PROBLEMS (%d):' % len(problems)] + ['  - ' + p for p in problems]
    open(os.path.join(outdir, 'summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
