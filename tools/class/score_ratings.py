#!/usr/bin/env python3
"""Score blind ratings against the answer key (standard library only).

    python3 score_ratings.py key.csv ratings.csv OUT_DIR

ratings.csv columns (one row per rater x stimulus; extra columns are ignored):
    rater, stimulus, category, valence, intensity, naturalness, comment
    rater       C1..C6 (same codes as the creators)
    stimulus    S01, S02, ... (the code shown in the tool)
    category    POS / NEG / NEU   (also accepts positive / negative / neutral)
    valence     -3 .. +3          (-3 very negative feedback, 0 neutral, +3 very positive feedback)
    intensity   1 .. 5
    naturalness 1 .. 5            (1 = clearly artificial, 5 = looks like a real person's expression)

Self-ratings (rater == creator of the stimulus) are excluded automatically.
Writes results.csv (one row per stimulus) and summary.txt.

The pass criteria below are fixed BEFORE rating starts (pre-registration). Edit them here, not after seeing data.
"""
import csv, math, os, sys
from collections import Counter, defaultdict

MIN_RATERS = 3          # need at least this many non-creator ratings to judge a stimulus
MIN_HIT_RATE = 0.80     # share of raters choosing the intended category (4 of 5 raters)
POS_MIN_VALENCE = 1.0   # POS: mean valence must be >= this
NEG_MAX_VALENCE = -1.0  # NEG: mean valence must be <= this
NEU_MAX_ABS_VALENCE = 0.75  # NEU: |mean valence| must be <= this
MIN_NATURALNESS = 3.0   # mean naturalness must be >= this

CATS = ('POS', 'NEG', 'NEU')
ALIASES = {'POS': 'POS', 'POSITIVE': 'POS', 'NEG': 'NEG', 'NEGATIVE': 'NEG', 'NEU': 'NEU', 'NEUTRAL': 'NEU'}


def mean(x): return sum(x) / len(x) if x else float('nan')
def sd(x):
    if len(x) < 2: return float('nan')
    m = mean(x); return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))
def f2(v): return '' if v != v else f'{v:.2f}'


def fleiss_kappa(tables):
    """tables: list of per-item Counters over CATS. Generalised Fleiss' kappa (items may have different rater counts)."""
    items = [t for t in tables if sum(t.values()) >= 2]
    if not items: return float('nan')
    total = sum(sum(t.values()) for t in items)
    p = {c: sum(t[c] for t in items) / total for c in CATS}
    P = [(sum(t[c] ** 2 for c in CATS) - sum(t.values())) / (sum(t.values()) * (sum(t.values()) - 1)) for t in items]
    Pbar, Pe = mean(P), sum(v ** 2 for v in p.values())
    return (Pbar - Pe) / (1 - Pe) if Pe < 1 else float('nan')


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    key_path, ratings_path, out = sys.argv[1:]
    os.makedirs(out, exist_ok=True)
    key = {r['stimulus'].strip().upper(): r for r in csv.DictReader(open(key_path, encoding='utf-8-sig'))}
    problems, seen = [], set()
    data = defaultdict(list)  # stimulus -> list of rating dicts
    raters = set()
    for ln, r in enumerate(csv.DictReader(open(ratings_path, encoding='utf-8-sig')), start=2):
        r = {k.strip().lower(): (v or '').strip() for k, v in r.items() if k}
        rater, stim = r.get('rater', '').upper(), r.get('stimulus', '').upper()
        if not rater and not stim: continue
        if stim not in key: problems.append(f'line {ln}: unknown stimulus "{stim}"'); continue
        if (rater, stim) in seen: problems.append(f'line {ln}: duplicate rating of {stim} by {rater}; kept the first'); continue
        seen.add((rater, stim)); raters.add(rater)
        if rater == key[stim]['creator'].upper(): continue  # self-rating excluded
        cat = ALIASES.get(r.get('category', '').upper())
        if not cat: problems.append(f'line {ln}: {rater} {stim}: category "{r.get("category")}" not POS/NEG/NEU; row skipped'); continue
        def num(field, lo, hi):
            try:
                v = float(r.get(field, ''))
            except ValueError:
                problems.append(f'line {ln}: {rater} {stim}: {field} "{r.get(field)}" is not a number; left blank'); return None
            if not lo <= v <= hi:
                problems.append(f'line {ln}: {rater} {stim}: {field} {v} outside {lo}..{hi}; left blank'); return None
            return v
        data[stim].append({'rater': rater, 'category': cat, 'valence': num('valence', -3, 3),
                           'intensity': num('intensity', 1, 5), 'naturalness': num('naturalness', 1, 5),
                           'comment': r.get('comment', '')})
    for rater in sorted(raters):
        missing = [s for s in key if key[s]['creator'].upper() != rater and (rater, s) not in seen]
        if missing: problems.append(f'{rater}: no rating for {len(missing)} stimuli ({", ".join(sorted(missing)[:6])}{"..." if len(missing) > 6 else ""})')

    rows, tables, confusion = [], [], {c: Counter() for c in CATS}
    for stim in sorted(key):
        k, rs = key[stim], data.get(stim, [])
        intended = k['category'].upper()
        t = Counter(x['category'] for x in rs); tables.append(t)
        for c, n in t.items(): confusion[intended][c] += n
        n = len(rs); hit = t[intended] / n if n else float('nan')
        val = [x['valence'] for x in rs if x['valence'] is not None]
        inten = [x['intensity'] for x in rs if x['intensity'] is not None]
        nat = [x['naturalness'] for x in rs if x['naturalness'] is not None]
        mv, mn = mean(val), mean(nat)
        reasons = []
        if n < MIN_RATERS: reasons.append(f'only {n} raters')
        if n and hit < MIN_HIT_RATE: reasons.append(f'agreement {hit:.0%} < {MIN_HIT_RATE:.0%}')
        if val:
            if intended == 'POS' and mv < POS_MIN_VALENCE: reasons.append(f'valence {mv:+.2f} < {POS_MIN_VALENCE:+.1f}')
            if intended == 'NEG' and mv > NEG_MAX_VALENCE: reasons.append(f'valence {mv:+.2f} > {NEG_MAX_VALENCE:+.1f}')
            if intended == 'NEU' and abs(mv) > NEU_MAX_ABS_VALENCE: reasons.append(f'|valence| {abs(mv):.2f} > {NEU_MAX_ABS_VALENCE}')
        else: reasons.append('no valence ratings')
        if nat and mn < MIN_NATURALNESS: reasons.append(f'naturalness {mn:.2f} < {MIN_NATURALNESS}')
        modal = t.most_common(1)[0][0] if t else ''
        rows.append({'stimulus': stim, 'creator': k['creator'], 'intended': intended, 'label': k['label'], 'n_raters': n,
                     'POS': t['POS'], 'NEG': t['NEG'], 'NEU': t['NEU'], 'modal': modal, 'agreement': f2(hit),
                     'valence_mean': f2(mv), 'valence_sd': f2(sd(val)), 'intensity_mean': f2(mean(inten)),
                     'naturalness_mean': f2(mn), 'PASS': 'yes' if not reasons else 'no', 'reasons': '; '.join(reasons),
                     'comments': ' | '.join(f'{x["rater"]}: {x["comment"]}' for x in rs if x['comment'])})
    with open(os.path.join(out, 'results.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    L = ['Blind rating results', f'stimuli: {len(rows)}; raters: {", ".join(sorted(raters))}; ratings used (self excluded): {sum(len(v) for v in data.values())}',
         f'criteria: >= {MIN_RATERS} raters; agreement >= {MIN_HIT_RATE:.0%}; POS valence >= {POS_MIN_VALENCE:+.1f}; NEG <= {NEG_MAX_VALENCE:+.1f}; '
         f'NEU |valence| <= {NEU_MAX_ABS_VALENCE}; naturalness >= {MIN_NATURALNESS}', '',
         f'PASSED: {sum(r["PASS"] == "yes" for r in rows)} of {len(rows)}']
    for c in CATS:
        rc = [r for r in rows if r['intended'] == c]
        L.append(f'  {c}: {sum(r["PASS"] == "yes" for r in rc)} of {len(rc)} passed')
    L += ['', 'By creator (passed / submitted):']
    for cr in sorted({r['creator'] for r in rows}, key=lambda c: int(c[1:]) if c[1:].isdigit() else c):
        rc = sorted([r for r in rows if r['creator'] == cr], key=lambda r: r['label'])
        L.append(f'  {cr}: {sum(r["PASS"] == "yes" for r in rc)} / {len(rc)}   ' + ', '.join(f'{r["label"]} {"OK" if r["PASS"] == "yes" else "x"}' for r in rc))
    L += ['', 'Confusion matrix (rows = intended, columns = rated; counts of ratings):', '         ' + ''.join(f'{c:>7}' for c in CATS)]
    for c in CATS:
        L.append(f'  {c:6} ' + ''.join(f'{confusion[c][d]:>7}' for d in CATS))
    L += ['', f"Fleiss' kappa (category, generalised for unequal raters per item): {f2(fleiss_kappa(tables))}",
          '  rough guide: < 0.40 weak, 0.40-0.60 moderate, 0.60-0.80 substantial, > 0.80 near-perfect', '',
          f'DATA PROBLEMS ({len(problems)}):'] + [f'  - {p}' for p in problems]
    open(os.path.join(out, 'summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
