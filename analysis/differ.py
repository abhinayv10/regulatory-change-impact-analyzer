import re
import difflib
from typing import List, Tuple
from analysis.models import ClauseAlignment, NumericChange, DeadlineItem

NUMERIC_PATTERN = r'\b((?:₹\s?)?\d+(?:\.\d+)?(?:%| crores?| lakhs?|)?)\b'
DEADLINE_PATTERN = r'(?:within\s+\d+\s+(?:days|months|years)|with effect from|not later than|by\s+[0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4}|\b\d{1,2}[\s\./-](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s\./-]\d{2,4}\b)'

STOP_WORDS = {"a", "the", "an", "of", "to", "in", "by", "for", "on", "at", "with", "and", "or", "that", "which", "this", "these", "those", "shall", "may", "be", "is", "are", "was", "were"}
REGULATORY_TERMS = {"exposure", "provisioning", "margin", "limit", "ratio", "threshold", "ceiling", "floor", "capital"}

def compute_word_diff(old_text: str, new_text: str) -> Tuple[float, int, int, int]:
    old_tokens = old_text.split()
    new_tokens = new_text.split()
    
    diff = list(difflib.ndiff(old_tokens, new_tokens))
    added = sum(1 for x in diff if x.startswith('+ '))
    removed = sum(1 for x in diff if x.startswith('- '))
    unchanged = sum(1 for x in diff if x.startswith('  '))
    
    total = len(old_tokens) + len(new_tokens)
    ratio = (added + removed) / total if total > 0 else 0.0
    return ratio, added, removed, unchanged

def is_valid_numeric(match_obj, text: str) -> bool:
    val = match_obj.group(1).lower()
    start_idx = match_obj.start()
    end_idx = match_obj.end()
    
    pre_window = text[max(0, start_idx-60):start_idx].lower()
    post_window = text[end_idx:min(len(text), end_idx+60)].lower()
    pre_tokens = pre_window.split()
    post_tokens = post_window.split()
    
    # EXCLUSION FILTERS
    # 1. adjacent to a / within 10 characters
    if '/' in text[max(0, start_idx-10):min(len(text), end_idx+10)]:
        return False
        
    # 2. 4-digit year 1900-2100
    if re.fullmatch(r'\d{4}', val.strip()):
        year = int(val.strip())
        if 1900 <= year <= 2100:
            return False
            
    # 3. date pattern within 15 chars
    date_context = text[max(0, start_idx-15):min(len(text), end_idx+15)]
    if re.search(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{4}|fy \d{4}-\d{2}', date_context, re.IGNORECASE):
        return False
        
    # 4. clause/para reference within 5 tokens before
    ref_words = {"paragraph", "para", "clause", "section", "chapter", "annex", "circular no", "ref", "schedule"}
    for word in ref_words:
        if any(word in t for t in pre_tokens[-5:]):
            return False

    # INCLUSION FILTERS
    is_included = False
    
    # 1. explicit unit attached or within 3 tokens
    units = {"%", "crore", "crores", "lakh", "lakhs", "days", "months", "per cent", "basis points", "bps", "times", "ratio", "₹", "usd"}
    if any(u in val for u in units) or any(u in t for t in post_tokens[:3] for u in units):
        is_included = True
        
    # 2. regulatory threshold language within 10 tokens
    thresh_words = ["shall not exceed", "minimum", "maximum", "ceiling", "floor", "at least", "not less than", "not more than", "upto", "limit of", "threshold", "capital adequacy", "exposure", "provisioning"]
    for tw in thresh_words:
        if tw in pre_window or tw in post_window:
            is_included = True
            
    # 3. Represent percentage or monetary
    if "%" in val or "per cent" in post_window:
        is_included = True
    if "₹" in val or "crore" in post_window or "lakh" in post_window:
        is_included = True
        
    return is_included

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

def extract_numerics(text: str) -> List[Tuple[str, str, str, str]]:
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
            
        # Get context label
        label = extract_label(text, m.start())
        
        # 6-word window for identical check
        pre_6 = " ".join(text[max(0, m.start()-50):m.start()].split()[-3:])
        post_6 = " ".join(text[m.end():min(len(text), m.end()+50)].split()[:3])
        window = f"{pre_6} {raw} {post_6}"
        
        results.append((raw, val, unit, label, window))
        
    return results

def extract_deadlines(text: str, clause_id: str) -> List[DeadlineItem]:
    matches = re.finditer(DEADLINE_PATTERN, text, re.IGNORECASE)
    deadlines = []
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
    return deadlines

def process_alignment(alignment: ClauseAlignment):
    if alignment.status == "UNCHANGED":
        return
        
    old_text = alignment.old_clause.text if alignment.old_clause else ""
    new_text = alignment.new_clause.text if alignment.new_clause else ""
    clause_id = alignment.new_clause.id if alignment.new_clause else alignment.old_clause.id
    
    ratio, _, _, _ = compute_word_diff(old_text, new_text)
    alignment.word_change_ratio = ratio
    
    if alignment.status == "MODIFIED" and ratio < 0.05:
        alignment.status = "UNCHANGED"
        
    # Numerics
    if alignment.status in ["MODIFIED", "ADDED"]:
        old_nums = extract_numerics(old_text)
        new_nums = extract_numerics(new_text)
        
        # simplified pairing by assuming order matches
        for (o_raw, o_val, o_unit, o_label, o_win), (n_raw, n_val, n_unit, n_label, n_win) in zip(old_nums, new_nums):
            # Exclude identical context window
            o_win_clean = o_win.replace(o_raw, "").strip()
            n_win_clean = n_win.replace(n_raw, "").strip()
            if o_win_clean == n_win_clean and o_win_clean != "":
                continue
                
            try:
                ov = float(o_val)
                nv = float(n_val)
                
                # Exclude sequential counters n and n+1
                if not o_unit and not n_unit and (nv == ov + 1 or nv == ov - 1):
                    continue
                    
                if ov != nv:
                    delta = nv - ov
                    delta_pct = abs(delta / ov) * 100 if ov != 0 else 100.0
                    alignment.numeric_changes.append(NumericChange(
                        label=o_label if o_label != "Numeric Modification" else n_label,
                        old_value=o_raw,
                        new_value=n_raw,
                        unit=n_unit or o_unit,
                        delta=delta,
                        delta_pct=delta_pct,
                        direction="NEUTRAL",
                        signal_type="",
                        significance=(delta_pct > 10.0)
                    ))
            except ValueError:
                pass

    # Deadlines
    if alignment.status in ["MODIFIED", "ADDED"]:
        alignment.deadlines = extract_deadlines(new_text, clause_id)
