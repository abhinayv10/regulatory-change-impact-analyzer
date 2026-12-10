# Planted-edit benchmark, test circulars (7 circulars, 70 variants)

Planted edits on test: {'number': 22, 'added': 63, 'date': 46, 'deleted': 45, 'wording': 34, 'moved': 39}

| System | Threshold | Alignment F1 | Change P | Change R | Change F1 | Numeric P | Numeric R | Harmless edits flagged |
|---|---|---|---|---|---|---|---|---|
| difflib_baseline (baseline) | - | 0.97 | 0.53 | 0.51 | 0.52 | n/a | 0.00 | 0.13 |
| greedy_fuzzy (as shipped) | 72.0 | 0.74 | 0.24 | 0.64 | 0.35 | n/a | 0.00 | 0.12 |
| greedy_fuzzy (tuned on dev) | 80 | 0.73 | 0.25 | 0.64 | 0.36 | n/a | 0.00 | 0.11 |
| hungarian_fuzzy (tuned on dev) | 50 | 1.00 | 0.99 | 0.66 | 0.79 | n/a | 0.00 | 0.00 |
| hungarian_tfidf (tuned on dev) | 40 | 1.00 | 1.00 | 0.67 | 0.80 | n/a | 0.00 | 0.00 |

Recall by edit type:

| System | added | date | deleted | number | wording | date value extracted |
|---|---|---|---|---|---|---|
| difflib_baseline (baseline) | 0.75 (n=63) | 0.39 (n=46) | 0.73 (n=45) | 0.00 (n=22) | 0.29 (n=34) | 0.37 |
| greedy_fuzzy (as shipped) | 1.00 (n=63) | 0.39 (n=46) | 0.96 (n=45) | 0.00 (n=22) | 0.29 (n=34) | 0.37 |
| greedy_fuzzy (tuned on dev) | 1.00 (n=63) | 0.39 (n=46) | 0.98 (n=45) | 0.00 (n=22) | 0.29 (n=34) | 0.37 |
| hungarian_fuzzy (tuned on dev) | 0.98 (n=63) | 0.39 (n=46) | 0.98 (n=45) | 0.00 (n=22) | 0.41 (n=34) | 0.37 |
| hungarian_tfidf (tuned on dev) | 1.00 (n=63) | 0.39 (n=46) | 1.00 (n=45) | 0.00 (n=22) | 0.41 (n=34) | 0.37 |
