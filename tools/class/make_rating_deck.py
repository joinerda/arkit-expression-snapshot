#!/usr/bin/env python3
"""Build blind rating decks from students' session files (standard library only).

    python3 make_rating_deck.py SUBMISSIONS_DIR OUT_DIR [--raters C1,C2,...] [--seed 2026]
                                 [--per-category 2]

Each submission must be a session JSON downloaded from the ARKit Expression Snapshot tool, named
`<CREATOR>_session_<anything>.json` (e.g. `C3_session_final.json`). Each expression label must start
with `<CREATOR>-<POS|NEG|NEU>-<n>`, for example `C3-NEG-2 skeptical frown`.

Writes to OUT_DIR:
  key.csv                  PRIVATE answer key: stimulus code -> creator, intended category, label, notes
  deck_<RATER>.json        one per rater: same stimuli, own random order, labels replaced by codes S01, S02, ...
  deck_all.json            the same stimuli in one random order (spare/projector copy)
  check_report.txt         problems found in the submissions

Decks are valid session files: raters open them with "Load JSON..." in the tool. Notes, detected values and
head pose are removed so nothing but the face itself hints at the intended category.
Exit code 1 if any submission has an error (the decks are still written from the valid expressions).
"""
import argparse, csv, glob, json, os, random, re, sys
from datetime import datetime, timezone

CATS = ('POS', 'NEG', 'NEU')
FILE_RE = re.compile(r'^(C\d+)_session.*\.json$', re.I)
LABEL_RE = re.compile(r'^\s*(C\d+)-(POS|NEG|NEU)-(\d+)\b\s*(.*)$', re.I)
N_CHANNELS = 52


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('submissions'); ap.add_argument('out')
    ap.add_argument('--raters', default='', help='comma-separated rater codes; default = all creator codes found')
    ap.add_argument('--seed', type=int, default=None, help='random seed (recorded in check_report.txt)')
    ap.add_argument('--per-category', type=int, default=2, help='expected expressions per category per creator')
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else random.randrange(1, 10**6)
    rng = random.Random(seed)
    os.makedirs(a.out, exist_ok=True)

    errors, warnings, stimuli, creators = [], [], [], set()
    files = sorted(glob.glob(os.path.join(a.submissions, '*.json')))
    if not files:
        sys.exit(f'No .json files in {a.submissions}')
    for path in files:
        name = os.path.basename(path)
        m = FILE_RE.match(name)
        if not m:
            errors.append(f'{name}: file name must look like C3_session_final.json; skipped'); continue
        creator = m.group(1).upper()
        if creator in creators:
            errors.append(f'{name}: a second file for {creator}; keep only one final file per student; skipped'); continue
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except Exception as e:
            errors.append(f'{name}: not valid JSON ({e}); skipped'); continue
        if doc.get('format') != 'arkit-expression-session':
            errors.append(f'{name}: not a session file from the tool; skipped'); continue
        creators.add(creator)
        counts, seen = {c: 0 for c in CATS}, set()
        for i, e in enumerate(doc.get('expressions', []), 1):
            label = str(e.get('label', ''))
            lm = LABEL_RE.match(label)
            if not lm:
                errors.append(f'{name}: expression {i} label "{label}" does not start with {creator}-POS-1 / -NEG- / -NEU-; skipped'); continue
            lc, cat, item, rest = lm.group(1).upper(), lm.group(2).upper(), int(lm.group(3)), lm.group(4)
            if lc != creator:
                errors.append(f'{name}: label "{label}" has creator {lc}, file is {creator}; skipped'); continue
            if (cat, item) in seen:
                errors.append(f'{name}: duplicate label {creator}-{cat}-{item}; skipped the second'); continue
            seen.add((cat, item))
            vals = e.get('values') or {}
            if len(vals) != N_CHANNELS:
                errors.append(f'{name}: {label}: has {len(vals)} values, expected {N_CHANNELS}; skipped'); continue
            if all(abs(float(v)) < 1e-6 for v in vals.values()) and cat != 'NEU':
                warnings.append(f'{name}: {label}: every value is 0 (blank face) but category is {cat}')
            big = [k for k, v in vals.items() if float(v) > 1.5 or float(v) < -0.5]
            if big:
                warnings.append(f'{name}: {label}: extreme values on {", ".join(big[:4])}{"..." if len(big) > 4 else ""} (check for texture artifacts)')
            counts[cat] += 1
            stimuli.append({'creator': creator, 'category': cat, 'item': item, 'label': label, 'name': rest.strip(),
                            'notes': str(e.get('notes', '')), 'source_file': name, 'expression_id': str(e.get('id', '')),
                            'values': {k: float(v) for k, v in vals.items()}})
        for c in CATS:
            if counts[c] != a.per_category:
                warnings.append(f'{name}: {counts[c]} {c} expressions (expected {a.per_category})')

    if not stimuli:
        sys.exit('No valid expressions found.')
    order = list(range(len(stimuli))); rng.shuffle(order)
    width = max(2, len(str(len(stimuli))))
    for n, idx in enumerate(order, 1):
        stimuli[idx]['code'] = f'S{n:0{width}d}'
    by_code = sorted(stimuli, key=lambda s: s['code'])

    with open(os.path.join(a.out, 'key.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['stimulus', 'creator', 'category', 'item', 'label', 'notes', 'source_file', 'expression_id'])
        for s in by_code:
            w.writerow([s['code'], s['creator'], s['category'], s['item'], s['label'], s['notes'], s['source_file'], s['expression_id']])

    now = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    def deck(seq, tag):
        return {'format': 'arkit-expression-session', 'formatVersion': 2, 'tool': 'rating deck (make_rating_deck.py)',
                'avatar': 'Microsoft Rocketbox Female_Adult_02 (MIT)', 'sessionCreatedUtc': now, 'savedUtc': now,
                'valueRange': [-1, 2], 'standardRange': [0, 1], 'deck': tag,
                'expressions': [{'id': s['code'], 'label': s['code'], 'notes': '', 'source': 'imported',
                                 'createdUtc': now, 'modifiedUtc': now, 'values': s['values'], 'detected': None,
                                 'headPose': None} for s in seq]}
    raters = [r.strip().upper() for r in a.raters.split(',') if r.strip()] or sorted(creators, key=lambda c: int(c[1:]))
    for r in raters:
        seq = by_code[:]; rng.shuffle(seq)
        json.dump(deck(seq, r), open(os.path.join(a.out, f'deck_{r}.json'), 'w', encoding='utf-8'), indent=1)
    seq = by_code[:]; rng.shuffle(seq)
    json.dump(deck(seq, 'all'), open(os.path.join(a.out, 'deck_all.json'), 'w', encoding='utf-8'), indent=1)

    lines = [f'Rating deck built {now}', f'seed: {seed}', f'submission files: {len(files)}; creators: {", ".join(sorted(creators))}',
             'stimuli: %d (%s)' % (len(stimuli), ', '.join('%s %d' % (c, sum(s['category'] == c for s in stimuli)) for c in CATS)),
             f'decks: {", ".join("deck_" + r + ".json" for r in raters)}, deck_all.json', '',
             f'ERRORS ({len(errors)}):'] + [f'  - {x}' for x in errors] + ['', f'WARNINGS ({len(warnings)}):'] + [f'  - {x}' for x in warnings]
    open(os.path.join(a.out, 'check_report.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print(f'\nKeep {os.path.join(a.out, "key.csv")} private until rating is finished.')
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
