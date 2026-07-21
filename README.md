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
