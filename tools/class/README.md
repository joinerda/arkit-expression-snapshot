# Class tools: validating feedback faces

## Take-turns rating (main procedure; see `student_handout.md`)

1. Each student makes N faces per category, sets **Intended category**, writes **Comments**, then clicks
   **Shuffle order** → **Download JSON** → saves it as `C#_session_final.json` and uploads it.
2. Presenters take turns in **Present** mode (Face 1, 2, … with everything else hidden). The others write a **1–9**
   score per face on `rating_sheet.pdf` (1–3 negative, 4–6 neutral, 7–9 positive).
3. Enter the sheets as `ratings_template.csv` (`rater, presenter, 1, 2, …`) and run
   `python3 score_turns.py <submissions> ratings.csv <results>`. The session files are the answer key:
   Face k = the k-th face in the file, and the category comes from the Intended category field.
   A face passes if at least 80 % of the other raters score it inside its band (constants at the top of the script).

## Mixed, coded deck (optional, stronger blinding)

Standard-library Python 3 (works with macOS's built-in 3.9). No installs needed.

1. Students upload `C#_session_final.json` files, with labels like `C3-NEG-2 skeptical frown`.
2. `python3 make_rating_deck.py <submissions> <decks> --seed <n>` checks the files and writes `key.csv` (keep private),
   one shuffled `deck_C#.json` per rater (labels replaced by codes S01…), `deck_all.json`, and `check_report.txt`.
3. Raters load their deck in the tool (Load JSON…), cover the slider panel, and fill in `rating_sheet.pdf`. They then
   enter the sheet as CSV (`ratings_template.csv`: rater, stimulus, category, valence, intensity, naturalness, comment).
4. `python3 score_ratings.py key.csv ratings.csv <results>` writes `results.csv` (per stimulus) and `summary.txt`
   (pass counts, by-creator table, confusion matrix, Fleiss' kappa, data problems). Self-ratings are excluded. Pass
   criteria are constants at the top of the script; fix them before rating.

Tested on synthetic fixtures with planted errors (bad labels, a misnamed file, missing items, unknown or duplicate
codes, out-of-range and non-numeric ratings). A generated deck loads in the tool showing only the codes.
