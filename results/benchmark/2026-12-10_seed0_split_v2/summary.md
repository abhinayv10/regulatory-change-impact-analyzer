# Planted-edit benchmark, test circulars (13 circulars, 130 variants)

Planted edits on test: {'wording': 95, 'deleted': 105, 'moved': 95, 'date': 80, 'added': 92, 'number': 53}

| System | Threshold | Alignment F1 | Change P | Change R | Change F1 | Numeric P | Numeric R | Harmless edits flagged |
|---|---|---|---|---|---|---|---|---|
| difflib_baseline (baseline) | - | 0.97 | 0.57 | 0.79 | 0.66 | 1.00 | 0.38 | 0.09 |
| greedy_fuzzy (original threshold) | 72.0 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.45 | 0.00 |
| greedy_fuzzy (tuned on dev) | 80 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.45 | 0.00 |
| hungarian_fuzzy (tuned on dev) | 50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.45 | 0.00 |
| hungarian_tfidf (tuned on dev) | 40 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.45 | 0.00 |

Recall by edit type:

| System | added | date | deleted | number | wording | date value extracted |
|---|---|---|---|---|---|---|
| difflib_baseline (baseline) | 0.82 (n=92) | 0.84 (n=80) | 0.72 (n=105) | 0.91 (n=53) | 0.73 (n=95) | 0.10 |
| greedy_fuzzy (original threshold) | 1.00 (n=92) | 1.00 (n=80) | 0.99 (n=105) | 1.00 (n=53) | 1.00 (n=95) | 0.10 |
| greedy_fuzzy (tuned on dev) | 1.00 (n=92) | 1.00 (n=80) | 1.00 (n=105) | 1.00 (n=53) | 1.00 (n=95) | 0.10 |
| hungarian_fuzzy (tuned on dev) | 0.99 (n=92) | 1.00 (n=80) | 0.99 (n=105) | 1.00 (n=53) | 1.00 (n=95) | 0.10 |
| hungarian_tfidf (tuned on dev) | 1.00 (n=92) | 1.00 (n=80) | 1.00 (n=105) | 1.00 (n=53) | 1.00 (n=95) | 0.10 |
