import re
import difflib
import logging
from typing import List, Tuple
from analysis.models import ClauseAlignment, NumericChange, DeadlineItem

# Setup debug logger
debug_logger = logging.getLogger("numeric_filter")
debug_logger.setLevel(logging.DEBUG)
fh = logging.FileHandler("debug_numeric_filter.log", encoding="utf-8")
fh.setFormatter(logging.Formatter('%(asctime)s - %(message)s'))
debug_logger.addHandler(fh)

NUMERIC_PATTERN = r'\b((?:₹\s?)?\d+(?:\.\d+)?(?:%| crores?| lakhs?|)?)\b'

DEADLINE_PATTERN = r'(?:within\s+\d+\s+(?:days|months|years)|with effect from|not later than|by\s+[0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4}|\b\d{1,2}[\s\./-](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s\./-]\d{2,4}\b)'

EFFECTIVE_DATE_PATTERNS = [
    r"with immediate effect",
    r"with effect from\s+([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
    r"with effect from\s+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    r"shall come into effect\s+(?:on\s+)?([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
    r"effective from\s+(?:the\s+)?(?:date of this circular|date of issue)",
    r"instructions issued as on\s+([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
    r"as on\s+([A-Za-z]+\s+\d{2},?\s+\d{4})",
]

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

def is_valid_numeric(match_obj, text: str) -> bool:
    val = match_obj.group(1).lower()
    start_idx = match_obj.start()
    end_idx = match_obj.end()
    
    pre_window = text[max(0, start_idx-150):start_idx].lower()
    post_window = text[end_idx:min(len(text), end_idx+150)].lower()
    pre_tokens = pre_window.split()
    post_tokens = post_window.split()
    
    context = pre_window[-30:] + "[" + val + "]" + post_window[:30]
    
    # EXCLUSION FILTERS
    # 1. adjacent to a / within 10 characters
    if '/' in text[max(0, start_idx-10):min(len(text), end_idx+10)]:
        debug_logger.debug(f"Discarded [{val}] - Reason: Circular Reference (Slash proximity). Context: {context}")
        return False
        
    # 2. 4-digit year 1900-2100
    if re.fullmatch(r'\d{4}', val.strip()):
        year = int(val.strip())
        if 1900 <= year <= 2100:
            debug_logger.debug(f"Discarded [{val}] - Reason: 4-digit Year. Context: {context}")
            return False
            
    # 3. date pattern within 15 chars
    date_context = text[max(0, start_idx-15):min(len(text), end_idx+15)]
    if re.search(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{4}|fy \d{4}-\d{2}', date_context, re.IGNORECASE):
        debug_logger.debug(f"Discarded [{val}] - Reason: Date Pattern in proximity. Context: {context}")
        return False
        
    # 4. clause/para reference within 5 tokens before
    ref_words = {"paragraph", "para", "clause", "section", "chapter", "annex", "circular no", "ref", "schedule"}
    for word in ref_words:
        if any(word in t for t in pre_tokens[-5:]):
            debug_logger.debug(f"Discarded [{val}] - Reason: Clause/Para literal. Context: {context}")
            return False

    # 5. Dotted notation reference
    dotted_context = text[max(0, start_idx-15):min(len(text), end_idx+15)]
    if re.search(r'\w+\.\w+\.\w+', dotted_context):
        debug_logger.debug(f"Discarded [{val}] - Reason: Dotted notation reference. Context: {context}")
        return False

    # INCLUSION FILTERS
    # Check trigger phrases across a 20-token window (~120 chars approximation or exact token search)
    # Using substring search over the extended string window for robustness.
    # We allow the trigger phrase to be in either pre or post window
    
    full_search_window = text[max(0, start_idx-120):min(len(text), end_idx+120)].lower()
    
    for phrase in REGULATORY_TRIGGER_PHRASES:
        if phrase in full_search_window:
            debug_logger.debug(f"Kept [{val}] - Reason: Trigger phrase '{phrase}' found. Context: {context}")
            return True
            
    units = {"%", "crore", "crores", "lakh", "lakhs", "days", "months", "per cent", "basis points", "bps", "times", "ratio", "₹", "usd"}
    if any(u in val for u in units) or any(u in t for t in post_tokens[:3] for u in units):
        debug_logger.debug(f"Kept [{val}] - Reason: Explicit unit. Context: {context}")
        return True
        
    if "₹" in val or "crore" in post_window or "lakh" in post_window:
        debug_logger.debug(f"Kept [{val}] - Reason: Monetary amounts. Context: {context}")
        return True

    debug_logger.debug(f"Discarded [{val}] - Reason: No trigger phrases or units detected. Context: {context}")
    return False

def extract_label(text: str, start_idx: int) -> str:
    pre_window = text[max(0, start_idx-100):start_idx]
    tokens = [t for t in pre_window.split() if t.lower() not in STOP_WORDS]
    
    if not tokens:
        return "Numeric Modification"
        
    last_4 = " ".join(tokens[-4:])
    last_8 = " ".join(tokens[-8:])
    
    if any(term in last_8.lower() for term in REGULATORY_TERMS):
        return last_8
    return last_4

def extract_numerics(text: str) -> List[Tuple[str, str, str, str, str]]:
    matches = re.finditer(NUMERIC_PATTERN, text, re.IGNORECASE)
    results = []
    
    for m in matches:
        if not is_valid_numeric(m, text):
            continue
            
        raw = m.group(1)
        val = raw.replace("₹", "").replace("%", "").replace("crores", "").replace("crore", "").replace("lakhs", "").replace("lakh", "").strip()
        unit = ""
        if "%" in raw: unit = "%"
        elif "₹" in raw: unit = "₹"
        
        post_window = text[m.end():min(len(text), m.end()+20)].lower().split()
        if not unit and post_window:
            if "crore" in post_window[0] or "crores" in post_window[0]: unit = "crore"
            elif "lakh" in post_window[0] or "lakhs" in post_window[0]: unit = "lakh"
            elif "days" in post_window[0]: unit = "days"
            elif "months" in post_window[0]: unit = "months"
            elif "per" in post_window[0] and len(post_window)>1 and "cent" in post_window[1]: unit = "%"
            
        label = extract_label(text, m.start())
        
        pre_6 = " ".join(text[max(0, m.start()-50):m.start()].split()[-3:])
        post_6 = " ".join(text[m.end():min(len(text), m.end()+50)].split()[:3])
        window = f"{pre_6} {raw} {post_6}"
        
        results.append((raw, val, unit, label, window))
        
    return results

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
            
    return deadlines

def process_alignment(alignment: ClauseAlignment, release_date: str = None):
    if alignment.status == "UNCHANGED":
        return
        
    old_text = alignment.old_clause.text if alignment.old_clause else ""
    new_text = alignment.new_clause.text if alignment.new_clause else ""
    clause_id = alignment.new_clause.id if alignment.new_clause else alignment.old_clause.id
    
    ratio, _, _, _, diffs = compute_word_diff(old_text, new_text)
    alignment.word_change_ratio = ratio
    alignment.diff_tokens = diffs
    
    if alignment.status == "MODIFIED" and ratio < 0.05:
        alignment.status = "UNCHANGED"
        
    if alignment.status in ["MODIFIED", "ADDED"]:
        old_nums = extract_numerics(old_text)
        new_nums = extract_numerics(new_text)
        
        for (o_raw, o_val, o_unit, o_label, o_win), (n_raw, n_val, n_unit, n_label, n_win) in zip(old_nums, new_nums):
            o_win_clean = o_win.replace(o_raw, "").strip()
            n_win_clean = n_win.replace(n_raw, "").strip()
            if o_win_clean == n_win_clean and o_win_clean != "":
                continue
                
            try:
                ov = float(o_val)
                nv = float(n_val)
                
                if ov != nv:
                    delta = nv - ov
                    delta_pct = abs(delta / ov) * 100 if ov != 0 else 100.0
                    
                    eff_label = o_label if o_label != "Numeric Modification" else n_label
                    label_lower = eff_label.lower()
                    
                    is_increase = nv > ov
                    higher_is_tightening = ["provisioning", "capital", "margin", "risk weight", "net owned fund", "nof", "leverage"]
                    lower_is_tightening = ["exposure", "limit", "ceiling", "threshold", "ratio", "floor"]
                    
                    if any(term in label_lower for term in higher_is_tightening):
                        direction = "TIGHTENING" if is_increase else "LOOSENING"
                        signal_type = f"THRESHOLD_{direction}"
                    elif any(term in label_lower for term in lower_is_tightening):
                        direction = "LOOSENING" if is_increase else "TIGHTENING"
                        signal_type = f"THRESHOLD_{direction}"
                    else:
                        direction = "INCREASE" if is_increase else "DECREASE"
                        signal_type = "THRESHOLD_MODIFICATION"

                    alignment.numeric_changes.append(NumericChange(
                        label=eff_label,
                        old_value=o_raw,
                        new_value=n_raw,
                        unit=n_unit or o_unit,
                        delta=delta,
                        delta_pct=delta_pct,
                        direction=direction,
                        signal_type=signal_type,
                        significance=(delta_pct > 0.0), # Mark significant based on fingerprinter later, but keep it all
                        clause_id=clause_id
                    ))
            except ValueError:
                pass

    if alignment.status in ["MODIFIED", "ADDED"]:
        alignment.deadlines = extract_deadlines(new_text, clause_id, release_date)
