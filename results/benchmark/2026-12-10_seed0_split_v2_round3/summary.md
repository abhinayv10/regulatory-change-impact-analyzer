# Planted-edit benchmark, test circulars (13 circulars, 130 variants)

Planted edits on test: {'wording': 95, 'deleted': 105, 'moved': 98, 'date': 81, 'added': 95, 'number': 46}

| System | Threshold | Alignment F1 | Change P | Change R | Change F1 | Numeric P | Numeric R | Harmless edits flagged |
|---|---|---|---|---|---|---|---|---|
| difflib_baseline (baseline) | - | 0.97 | 0.56 | 0.78 | 0.65 | 1.00 | 0.89 | 0.09 |
| greedy_fuzzy (original threshold) | 72.0 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 |
| greedy_fuzzy (tuned on dev) | 80 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 |
| hungarian_fuzzy (tuned on dev) | 50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 |
| hungarian_tfidf (tuned on dev) | 40 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 |

Recall by edit type. The last column covers only planted date changes that follow a deadline phrase (by, on or before, from, till, extended to...): n = 16.

| System | added | date | deleted | number | wording | new deadline date in deadline list |
|---|---|---|---|---|---|---|
| difflib_baseline (baseline) | 0.81 (n=95) | 0.84 (n=81) | 0.71 (n=105) | 0.89 (n=46) | 0.73 (n=95) | 0.94 |
| greedy_fuzzy (original threshold) | 1.00 (n=95) | 1.00 (n=81) | 0.99 (n=105) | 1.00 (n=46) | 1.00 (n=95) | 1.00 |
| greedy_fuzzy (tuned on dev) | 1.00 (n=95) | 1.00 (n=81) | 1.00 (n=105) | 1.00 (n=46) | 1.00 (n=95) | 1.00 |
| hungarian_fuzzy (tuned on dev) | 0.99 (n=95) | 1.00 (n=81) | 0.99 (n=105) | 1.00 (n=46) | 1.00 (n=95) | 1.00 |
| hungarian_tfidf (tuned on dev) | 1.00 (n=95) | 1.00 (n=81) | 1.00 (n=105) | 1.00 (n=46) | 1.00 (n=95) | 1.00 |
