# Regulatory Change Impact Analyzer

Fully-local, offline-first regulatory circular monitoring and impact synthesis system for compliance teams.

---

## Overview

This project automatically digests regulatory circulars (e.g., from RBI or SEBI), compares new documents against previous versions on the same topic, and extracts highly-targeted **compliance impact briefs** with actionable directives.

The architecture emphasizes **deterministic analytics first**: a robust Python back-end performs hierarchical segmentation, clause alignment (`rapidfuzz`), word-level difference mapping (`difflib`), and surgical numeric/deadline extraction. The Language Model (powered by Ollama) is used strictly as a localized finishing layer to generate plain-English summaries, preventing hallucination by relying entirely on pre-calculated analytical truth arrays. 

It can run entirely via an API-free, offline **Rule-Based Fallback** engine if LLM instances are unavailable.

<img width="2987" height="1592" alt="image" src="https://github.com/user-attachments/assets/f47a27cc-b070-473f-9e0c-8d3f16fe15e5" />

---

## Quick Start

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Start your local Ollama server (optional, but required for LLM synthesis)
ollama serve

# 3. Pull the default model (Llama 3 or Mistral)
ollama pull llama3

# 4. Launch the application
python -m streamlit run app.py
```

All commands above are heavily tested out of the box. You can upload any pair of PDF circulars in the `Manual Analysis` tab to instantly view structural clause diffs and compliance impact briefs.

---

## Project Structure

```
.
├── config.yaml                 # Configuration for paths, models, and thresholds
├── requirements.txt
├── app.py                      # Main Streamlit application entrypoint
├── README.md
│
├── ingestion/
│   ├── parser.py               # PDF parsing and ftfy encoding cleaning
│   └── metadata.py             # Header, signature, and release date extractors
│
├── analysis/
│   ├── models.py               # Central dataclasses (ClauseAlignment, DocumentAnalytics)
│   ├── segmenter.py            # Hierarchical regex segmentation of circulars
│   ├── aligner.py              # RapidFuzz sequence alignment (Old vs New clauses)
│   ├── differ.py               # Word-level ndiff, numeric, and effective date extraction
│   └── scorer.py               # Severity weighting logic based on constraints
│
├── llm/
│   ├── prompt_builder.py       # Strict, constrained JSON-schema templating
│   ├── executor.py             # Ollama API dispatcher
│   └── fallback.py             # Highly intelligent rule-based template generation
│
├── monitor/
│   └── scheduler.py            # Automated polling logic for new RBI/SEBI publications
│
├── export/
│   └── pdf_exporter.py         # ReportLab PDF Generation for formal briefs
│
└── ui/
    ├── tab_manual.py           # GUI for document upload and Layer 1-6 pipelining
    ├── tab_diff.py             # Granular clause-level visual diff viewer
    ├── tab_brief.py            # Displays the final generated actionable insights
    └── tab_monitor.py          # Dashboard for tracking active tracking schedulers
```

---

## Configuration (`config.yaml`)

Edit this file to tune constraints and LLM connections:

```yaml
llm:
  provider: ollama
  model: llama3        # The backbone LLM (requires 'ollama run llama3')
  temperature: 0.1
  max_tokens: 1000

monitor:
  check_interval_hours: 12
  sources:
    - rbi
    - sebi
  demo_mode: false     # Set to true to test the scheduler against mock payloads

thresholds:
  numeric_significance: 10.0  # Percentage drift requiring immediate flag
```

---

## Core Analytical Engine

The framework ensures accuracy by performing extraction predictably across **7 Sequential Layers**:

1. **Ingestion:** Parses binary PDFs, normalizing errant encodings utilizing `ftfy` and scanning for master headings.
2. **Segmentation:** Fractures dense, unstructured regulatory text into explicit clauses maintaining parent-child dependencies.
3. **Alignment:** Connects modified or deleted clauses between an old circular and a new circular based on TF-IDF scoring.
4. **Diff Engine (`differ.py`):** The core intelligence engine. Computes a localized Flesch-Kincaid delta and extracts isolated numeric threshold modifications using aggressive 20-word contextual windows looking for exact regulatory triggers (`"shall not exceed"`, `"exposure limit"`).
5. **Insights Tracker:** Flags specific documents with industry impacts ("NBFCs", "Scheduled Commercial Banks").
6. **Synthesis:** Dispatches the deterministic `DocumentAnalytics` array to `Ollama`, or hands it off to `fallback.py` to recursively generate structured summaries without external APIs.
7. **Export:** Compiles insights into downloadable `pdf_exporter` artifacts.

---

## Deterministic Fallback Logic

This project leverages a sophisticated `IMPLICATION_TEMPLATES` mapping schema to synthesize analytics even when Ollama is offline. The system dynamically reads `NumericChange` arrays and converts them into explicit commands:

| Signal Type | Example Generated Action |
|---|---|
| `THRESHOLD_TIGHTENING` | "Banks must maintain higher provisioning limits than previously required." |
| `THRESHOLD_LOOSENING` | "Banks may reduce exposure floors from current levels." |
| `DEADLINE_COMPRESSION` | "Compliance window has shortened — internal timelines must be revised." |

---

## Data Models

All passing data relies on rigid standard containers. Notable dataclasses:

| Object | Description |
|---|---|
| `DocumentAnalytics` | Master payload holding arrays of modifications, dates, and Flesch-Kincaid read scores. |
| `ClauseAlignment` | Contains specific `difflib.ndiff` strings for granular presentation in the UI. |
| `NumericChange` | Structured delta containing old value, new value, units, scale difference, and local context tag. |

---

## Expected Output format

When passing a new circular representing significant risk parameter adjustments, the fallback builder returns output in this configuration immediately to the UI:

```text
Summary: 
RBI has updated the RBI/2024-25/55 Circular, effective April 24, 2024. The most significant change is to standard asset provisioning: the requirement moves from 0.25% to 0.40% (tightened). 14 of 44 clauses modified. 

Key Changes: 
- Provisioning Floor: requirement changed from 0.25% to 0.40% (+15.0%). Banks must maintain higher capital buffers than previously required.
- Clause 14: new language added — "non-banking financial companies must ensure..."

Actions Required:
- Scheduled Commercial Banks must increase provisioning on standard NBFC exposures as required by the modified clause.
- Immediate action required: compliance deadline identified as May 01, 2024.
```

---

## Accuracy: planted-edit benchmark (synthetic)

**What this measures.** Nobody hand-labelled these results. A script takes real, public RBI and SEBI circulars, plants edits it chooses itself (a changed percentage, a moved date, a swapped "shall" for "may", an added or deleted clause, a clause moved elsewhere, clauses renumbered after an insertion) and logs every edit. The analyser then compares the original with the edited copy, and its output is scored against that log. Planted edits are cleaner than real amendments, so treat these as an upper bound on real-world accuracy. Segmentation is not measured: the edited copy is laid out so the analyser splits it into the same clauses as the original.

**Data.** 18 circulars fetched on 10 Dec 2026 with the repo's own scrapers (`scripts/fetch_circulars.py`; one scanned SEBI PDF with no text was skipped). RBI text comes from the circular web pages because rbidocs.rbi.org.in rejected scripted PDF downloads. Circulars are split once, by circular, into 11 development and 7 test circulars. Thresholds are tuned on development only. A second batch of 13 SEBI circulars was fetched later the same day as a fresh test set for the re-run after the fixes (`benchmark/split_v2.json`).

**First run, before the fixes: results on the 7 test circulars** (70 variants; planted: 63 added, 45 deleted, 46 date, 34 wording, 22 number, 39 moved). From `results/benchmark/2026-12-10_seed0/summary.md`:

| System | Clause matching F1 | Change precision | Change recall | Change F1 | Number-change recall | Harmless edits wrongly flagged |
|---|---|---|---|---|---|---|
| Baseline: line diff (difflib) | 0.97 | 0.53 | 0.51 | 0.52 | 0.00 | 13% |
| Analyser before fixes (greedy RapidFuzz, threshold 72) | 0.74 | 0.24 | 0.64 | 0.35 | 0.00 | 12% |
| Hungarian matching, RapidFuzz scores (threshold 50, tuned on dev) | 1.00 | 0.99 | 0.66 | 0.79 | 0.00 | 0% |
| Hungarian matching, TF-IDF character vectors (threshold 40, tuned on dev) | 1.00 | 1.00 | 0.67 | 0.80 | 0.00 | 0% |

**What the benchmark found, and the fixes.** Two bugs explained most of the errors above. Both are now fixed, with regression tests in `tests/test_fixes.py`:
1. `analysis/differ.py` `process_alignment` relabelled a modified clause as unchanged when under 5% of its words differed, so a single changed number, date or "shall/may" in a normal-length clause was dropped. Now only text that is identical apart from whitespace counts as unchanged.
2. `analysis/aligner.py` keyed new clauses by clause id. Real circulars repeat ids such as "(a)" or "1." across sections, so later clauses overwrote earlier ones and were mismatched. Clauses are now tracked by position.

**Results after the fixes**, on 13 SEBI circulars fetched after the first run and never used before (130 variants; planted: 92 added, 105 deleted, 80 date, 95 wording, 53 number, 95 moved). Thresholds were re-tuned on the 18 circulars from the first run. From `results/benchmark/2026-12-10_seed0_split_v2/summary.md`:

| System | Clause matching F1 | Change precision | Change recall | Number-change recall | Harmless edits wrongly flagged |
|---|---|---|---|---|---|
| Baseline: line diff (difflib) | 0.97 | 0.57 | 0.79 | 0.38 | 9% |
| Analyser, greedy RapidFuzz, threshold 72 (default) | 1.00 (1 wrong pair in 2,995) | 1.00 (2 false alarms in 426) | 1.00 (1 miss in 425) | 0.45 | 0% |
| Hungarian, RapidFuzz scores (threshold 50) | 1.00 | 1.00 | 1.00 | 0.45 | 0% |
| Hungarian, TF-IDF character vectors (threshold 40) | 1.00 | 1.00 | 1.00 | 0.45 | 0% |

What this means:
- After the fixes, the analyser finds almost every planted clause-level change and flags none of the harmless moves or renumbering. The greedy and Hungarian matchers tie, so the app keeps the greedy matcher by default. Set `fuzzy_matching.method: hungarian` in `config.yaml` to switch. This benchmark is now too easy to separate the two: it would need harder edits, such as clauses rewritten in new words.
- Reading the values themselves was still weak at this point: only 45% of planted number changes came out with the right old and new values. That was fixed in round 3 below.
- Segmentation is not measured (see above). On these circulars it also misses list markers written as "a)" rather than "(a)".

**Round 3: reading changed values.** Three more fixes in `analysis/differ.py`, with tests in `tests/test_fixes.py`:
1. Amounts with digit grouping are read in full. ₹20,000 crore had been read as ₹20, and "Rs." and "INR" were not recognised.
2. "working days", "business days" and "calendar days" count as time units, so "within 15 working days" becomes "within 8 working days" is reported as a tightened deadline.
3. A calendar date after a deadline phrase ("on or before March 31, 2026", "extended to June 30, 2027", "w.e.f.") goes into the deadline list. Reference dates such as "circular dated May 26, 2025" are deliberately left out.

The benchmark itself also changed: it had treated "rs" at the end of words such as "investors" as a rupee sign, so it planted some edits on footnote numbers. And the deadline check now only counts planted dates that follow a deadline phrase.

Results on the same 13 test circulars (`results/benchmark/2026-12-10_seed0_split_v2_round3/summary.md`): the analyser reported all 46 planted number changes with the right old and new values, with no wrong ones, and all 16 changed deadline dates. Change detection and harmless-edit results are unchanged from round 2. **Caveat:** the "working days" gap was found by looking at misses on these test circulars, so they are no longer a clean held-out set for value reading. On the development circulars, number recall was 56 of 57 and deadlines 34 of 34. A clean check needs circulars published after 10 Dec 2026: re-run `scripts/fetch_circulars.py` later and add their ids to a new split file.

Re-run:

```
pip install -r requirements.txt -r requirements-benchmark.txt
python scripts/fetch_circulars.py        # downloads into data/circulars/ (not committed)
python scripts/run_benchmark.py --split-file benchmark/split_v2.json   # writes results/benchmark/<date>_seed0_split_v2/ (rename it to keep earlier runs)
python -m pytest tests
```

## Requirements

```text
torch>=2.0.0
numpy>=1.24.0
streamlit>=1.29.0
pdfplumber>=0.10.3
rapidfuzz>=3.5.2
reportlab>=4.0.8
ftfy>=6.1.3
scikit-learn>=1.3.2
```
