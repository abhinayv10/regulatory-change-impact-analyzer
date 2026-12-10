import re
import difflib
from functools import lru_cache
from typing import List, Tuple, Optional

import yaml
from rapidfuzz import fuzz

from analysis.models import ClauseAlignment, NumericChange, DeadlineItem


@lru_cache(maxsize=1)
def load_significance_threshold() -> float:
    """Minimum percentage drift for a numeric change to be flagged significant."""
    try:
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f) or {}
        return float(config.get('thresholds', {}).get('numeric_significance', 10.0))
    except Exception:
        return 10.0


# A number is only treated as a regulatory value if it carries an explicit unit
# (percentage, currency, or a time/ratio unit). Bare integers such as clause
# numbers (2.2), fiscal years (2024) and circular ids are therefore ignored.
_UNIT_ALT = r'(?:%|per\s?cent|percent|crores?|lakhs?|(?:working\s|business\s|calendar\s)?days?|months?|years?|weeks?|bps|basis\s?points|times|ratio)'
# Currency prefix (₹, Rs., INR), then either an Indian/Western digit-grouped
# number (1,00,000 / 20,000) or a plain one. Before 10 Dec 2026 commas were not
# allowed, so ₹20,000 crore was read as ₹20 (found by the planted-edit benchmark).
NUM_RE = re.compile(r'((?:₹|\bRs\.?|\bINR)\s?)?\b(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(' + _UNIT_ALT + r')?\b', re.IGNORECASE)

DEADLINE_PATTERN = r'(?:within\s+\d+\s+(?:days|months|years)|with effect from|not later than|by\s+[0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4}|\b\d{1,2}[\s\./-](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s\./-]\d{2,4}\b)'

EFFECTIVE_DATE_PATTERNS = [
    r"with immediate effect",
    r"with effect from\s+([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
    r"with effect from\s+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    r"(?:shall come into|comes? into|takes?)\s+effect\s+(?:on|from|w\.e\.f\.?)?\s*([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
    r"effective\s+(?:from\s+)?([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
    r"effective from\s+(?:the\s+)?(?:date of this circular|date of issue)",
    r"instructions issued as on\s+([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
    r"as on\s+([A-Za-z]+\s+\d{2},?\s+\d{4})",
]

MONTH_NAMES = r'(?:January|February|March|April|May|June|July|August|September|October|November|December)'
DEADLINE_TRIGGERS = r'(?:on or before|not later than|no later than|latest by|by|before|till|until|up to|upto|from|extended to|w\.e\.f\.?)'
DATED_DEADLINE_RE = re.compile(DEADLINE_TRIGGERS + r'\s+(?:the\s+)?(' + MONTH_NAMES + r'\s+\d{1,2},?\s+\d{4}|\d{1,2}(?:st|nd|rd|th)?\s+' + MONTH_NAMES + r',?\s+\d{4})', re.IGNORECASE)

REGULATORY_TRIGGER_PHRASES = [
    "shall not exceed", "shall not be less", "minimum", "maximum",
    "at least", "not less than", "not more than", "upto", "up to",
    "limit of", "ceiling of", "floor of", "threshold", "ratio",
    "per cent", "percent", "% of", "crore", "lakh", "basis points",
    "bps", "days from", "months from", "within", "capital adequacy",
    "exposure", "provisioning", "net owned fund", "nof", "tier",
    "risk weight", "margin", "collateral", "ltv", "leverage"
]

STOP_WORDS = {"a", "the", "an", "of", "to", "in", "by", "for", "on", "at", "with", "and", "or", "that", "which", "this", "these", "those", "shall", "may", "be", "is", "are", "was", "were"}
REGULATORY_TERMS = {"exposure", "provisioning", "margin", "limit", "ratio", "threshold", "ceiling", "floor", "capital"}

def compute_word_diff(old_text: str, new_text: str) -> Tuple[float, int, int, int, List[str]]:
    old_tokens = old_text.split()
    new_tokens = new_text.split()
    
    diff = list(difflib.ndiff(old_tokens, new_tokens))
    added = sum(1 for x in diff if x.startswith('+ '))
    removed = sum(1 for x in diff if x.startswith('- '))
    unchanged = sum(1 for x in diff if x.startswith('  '))
    
    total = len(old_tokens) + len(new_tokens)
    ratio = (added + removed) / total if total > 0 else 0.0
    return ratio, added, removed, unchanged, diff

def _normalize_unit(rupee: Optional[str], unit: Optional[str]) -> str:
    if not unit:
        return "₹" if rupee else ""
    u = unit.lower().replace(" ", "")
    if u.startswith("%") or "cent" in u:
        return "%"
    if u.startswith("crore"):
        return "crore"
    if u.startswith("lakh"):
        return "lakh"
    if u.endswith("day") or u.endswith("days"):
        return "days"
    if u.startswith("month"):
        return "months"
    if u.startswith("year"):
        return "years"
    if u.startswith("week"):
        return "weeks"
    if u == "bps" or "basis" in u:
        return "bps"
    if u in ("times", "ratio"):
        return u
    return u


def _context_key(text: str, start_idx: int, end_idx: int, span: int = 45) -> str:
    """Surrounding text with every digit blanked, so two versions of the same
    clause produce an identical key when only the number differs."""
    window = text[max(0, start_idx - span):min(len(text), end_idx + span)].lower()
    window = re.sub(r'\d+(?:\.\d+)?', '#', window)
    window = re.sub(r'\s+', ' ', window).strip()
    return window


def _clean_label(text: str, start_idx: int) -> str:
    """Short human-readable subject for the numeric, derived from preceding words.
    Strips clause numbers, quoted terms and stop words."""
    pre = text[max(0, start_idx - 90):start_idx]
    pre = re.sub(r'"[^"]*"', ' ', pre)            # drop quoted defined terms
    tokens = []
    for t in pre.split():
        tl = t.lower().strip('.,;:()')
        if not tl or tl in STOP_WORDS:
            continue
        if '/' in tl or any(ch.isdigit() for ch in tl):   # ids, dates, values like "10%"
            continue
        tokens.append(t.strip('.,;:()'))
    if not tokens:
        return "Numeric requirement"
    tail = tokens[-8:]
    # Prefer a phrase anchored on a known regulatory subject term.
    for i, tok in enumerate(tail):
        if tok.lower() in REGULATORY_TERMS:
            phrase = " ".join(tail[max(0, i - 3):i + 1])
            return phrase.strip()
    return " ".join(tokens[-4:]).strip()


def extract_regulatory_numbers(text: str) -> List[dict]:
    """Extract numbers that carry an explicit regulatory unit. Bare integers
    (clause ids, fiscal years, circular numbers, dates) are ignored because
    they have no adjacent unit."""
    results = []
    for m in NUM_RE.finditer(text):
        rupee, num, unit = m.group(1), m.group(2), m.group(3)
        norm_unit = _normalize_unit(rupee, unit)
        if not norm_unit:
            continue  # require an explicit unit -> high precision
        try:
            value = float(num.replace(",", ""))
        except ValueError:
            continue
        raw = m.group(0).strip()
        results.append({
            "value": value,
            "raw": raw,
            "unit": norm_unit,
            "label": _clean_label(text, m.start()),
            "key": _context_key(text, m.start(), m.end()),
        })
    return results


def _direction_for(label: str, is_increase: bool, unit: str = "") -> Tuple[str, str]:
    # Time units: a shorter window is a deadline compression (tightening).
    if unit in ("days", "weeks", "months", "years"):
        if is_increase:
            return "LOOSENING", "DEADLINE_EXTENSION"
        return "TIGHTENING", "DEADLINE_COMPRESSION"
    label_lower = label.lower()
    higher_is_tightening = ["provision", "capital", "margin", "risk weight",
                            "net owned fund", "nof", "leverage", "buffer"]
    lower_is_tightening = ["exposure", "limit", "ceiling", "threshold", "floor"]
    if any(term in label_lower for term in higher_is_tightening):
        direction = "TIGHTENING" if is_increase else "LOOSENING"
        return direction, f"THRESHOLD_{direction}"
    if any(term in label_lower for term in lower_is_tightening):
        direction = "LOOSENING" if is_increase else "TIGHTENING"
        return direction, f"THRESHOLD_{direction}"
    return ("INCREASE" if is_increase else "DECREASE"), "THRESHOLD_MODIFICATION"


def match_numeric_changes(old_nums: List[dict], new_nums: List[dict],
                          clause_id: str) -> List[NumericChange]:
    """Pair old/new numbers by matching their digit-blanked context (same unit),
    so a pure threshold change like 0.25% -> 0.40% is caught, and unrelated
    numbers are never paired positionally."""
    threshold = load_significance_threshold()
    changes = []
    used = set()
    for o in old_nums:
        best_j, best_score = None, -1.0
        for j, n in enumerate(new_nums):
            if j in used or n["unit"] != o["unit"]:
                continue
            score = fuzz.ratio(o["key"], n["key"])
            if score > best_score:
                best_score, best_j = score, j
        if best_j is None or best_score < 55:
            continue
        used.add(best_j)
        n = new_nums[best_j]
        ov, nv = o["value"], n["value"]
        if ov == nv:
            continue
        delta = nv - ov
        delta_pct = abs(delta / ov) * 100 if ov != 0 else 100.0
        label = o["label"] if o["label"] != "Numeric requirement" else n["label"]
        unit = n["unit"] or o["unit"]
        direction, signal_type = _direction_for(label, nv > ov, unit)
        changes.append(NumericChange(
            label=label,
            old_value=o["raw"],
            new_value=n["raw"],
            unit=n["unit"] or o["unit"],
            delta=delta,
            delta_pct=delta_pct,
            direction=direction,
            signal_type=signal_type,
            significance=(delta_pct >= threshold),
            clause_id=clause_id,
        ))
    return changes

def extract_deadlines(text: str, clause_id: str, release_date: str = None) -> List[DeadlineItem]:
    deadlines = []
    # General deadlines pattern
    matches = re.finditer(DEADLINE_PATTERN, text, re.IGNORECASE)
    for m in matches:
        raw = m.group(0)
        urgency = "STANDARD"
        if "within" in raw.lower() and "days" in raw.lower():
            nums = re.findall(r'\d+', raw)
            if nums and int(nums[0]) <= 30:
                urgency = "IMMEDIATE"
            elif nums and int(nums[0]) <= 90:
                urgency = "NEAR"
        deadlines.append(DeadlineItem(
            raw_text=raw,
            parsed_date=None,
            clause_id=clause_id,
            urgency=urgency
        ))
        
    # Effective dates patterns
    for p in EFFECTIVE_DATE_PATTERNS:
        matches = re.finditer(p, text, re.IGNORECASE)
        for m in matches:
            raw = m.group(0)
            parsed_d = None
            if "immediate effect" in raw.lower() or "date of this circular" in raw.lower():
                parsed_d = release_date if release_date and release_date != "UNKNOWN" else "Immediate (date of circular)"
            else:
                if len(m.groups()) > 0:
                    parsed_d = m.group(1)
            
            deadlines.append(DeadlineItem(
                raw_text=raw,
                parsed_date=parsed_d,
                clause_id=clause_id,
                urgency="IMMEDIATE" if "immediate" in raw.lower() else "STANDARD"
            ))

    # Calendar dates after a deadline phrase ("on or before March 31, 2026",
    # "extended to June 30, 2026"). Reference dates such as "circular dated
    # May 26, 2025" are deliberately not deadlines.
    for m in DATED_DEADLINE_RE.finditer(text):
        if any(d.parsed_date == m.group(1) or m.group(0) in d.raw_text for d in deadlines):
            continue  # already captured by an effective-date pattern
        deadlines.append(DeadlineItem(
            raw_text=m.group(0),
            parsed_date=m.group(1),
            clause_id=clause_id,
            urgency="STANDARD"
        ))

    return deadlines


def extract_document_effective_date(full_text: str, release_date: str = None) -> Optional[str]:
    """Scan the whole document for the compliance effective date. Circulars
    often state this in a boilerplate clause that is unchanged between versions
    (so per-clause deadline extraction misses it)."""
    for p in EFFECTIVE_DATE_PATTERNS:
        m = re.search(p, full_text, re.IGNORECASE)
        if not m:
            continue
        raw = m.group(0)
        if "immediate effect" in raw.lower() or "date of this circular" in raw.lower():
            return release_date if release_date and release_date != "UNKNOWN" else "Immediate (date of circular)"
        if m.groups() and m.group(1):
            return m.group(1).strip()
    return None


def process_alignment(alignment: ClauseAlignment, release_date: str = None):
    if alignment.status == "UNCHANGED":
        return
        
    old_text = alignment.old_clause.text if alignment.old_clause else ""
    new_text = alignment.new_clause.text if alignment.new_clause else ""
    clause_id = alignment.new_clause.id if alignment.new_clause else alignment.old_clause.id
    
    ratio, _, _, _, diffs = compute_word_diff(old_text, new_text)
    alignment.word_change_ratio = ratio
    alignment.diff_tokens = diffs
    
    # Only identical text (ignoring whitespace) counts as unchanged. An earlier
    # rule also treated clauses with under 5% of words changed as unchanged,
    # which hid single-number, single-date and "shall"/"may" edits in any
    # clause longer than about 40 words (found by the planted-edit benchmark).
    if alignment.status == "MODIFIED" and " ".join(old_text.split()) == " ".join(new_text.split()):
        alignment.status = "UNCHANGED"
        
    if alignment.status == "MODIFIED":
        old_nums = extract_regulatory_numbers(old_text)
        new_nums = extract_regulatory_numbers(new_text)
        alignment.numeric_changes = match_numeric_changes(old_nums, new_nums, clause_id)

    if alignment.status in ["MODIFIED", "ADDED"]:
        alignment.deadlines = extract_deadlines(new_text, clause_id, release_date)
