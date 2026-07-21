import re
from typing import List, Optional
from analysis.models import Clause

# Most specific patterns first so "3.1.1" is not consumed by the "3.1" rule.
# The trailing dot after a number is optional: circulars write both "3.1 Foo"
# and "3.1. Foo".
CLAUSE_PATTERNS = [
    (r'^\s*(\d+\.\d+\.\d+)\.?\s+', 3),          # 1.1.1
    (r'^\s*(\d+\.\d+)\.?\s+', 2),               # 1.1
    (r'^\s*(\d+)\.\s+', 1),                      # 1.
    (r'^\s*\(([a-z])\)\s+', 3),                 # (a)
    (r'^\s*\(([ivxlcdm]+)\)\s+', 4),            # (i)
    (r'^\s*([IVXLCDM]+)\.\s+', 1),              # Roman numerals I. II.
]

def segment_text(text: str) -> List[Clause]:
    lines = text.split('\n')
    clauses = []
    
    current_clause_id = None
    current_text = []
    current_depth = 0
    raw_clause_num = 1
    
    def save_clause():
        nonlocal current_clause_id, current_text, current_depth, raw_clause_num
        if current_text:
            content = " ".join(current_text).strip()
            if content:
                cid = current_clause_id if current_clause_id else f"para_{raw_clause_num}"
                clauses.append(Clause(
                    id=cid,
                    heading=None,
                    text=content,
                    depth=current_depth,
                    page_hint=0
                ))
            raw_clause_num += 1
            current_text = []

    for line in lines:
        line_stripped = line.strip()
        if not line_stripped:
            continue
            
        matched = False
        for pattern, depth in CLAUSE_PATTERNS:
            match = re.search(pattern, line)
            if match:
                save_clause()
                current_clause_id = match.group(1)
                current_depth = depth
                current_text.append(line[match.end():].strip())
                matched = True
                break
                
        if not matched:
            current_text.append(line_stripped)
            
    save_clause()
    
    return clauses
