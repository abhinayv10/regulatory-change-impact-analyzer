from typing import List
from rapidfuzz import process, fuzz
import yaml
from analysis.models import Clause, ClauseAlignment

def load_threshold() -> float:
    try:
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
            return config.get('fuzzy_matching', {}).get('threshold', 72.0)
    except Exception:
        return 72.0

def align_clauses(old_clauses: List[Clause], new_clauses: List[Clause]) -> List[ClauseAlignment]:
    threshold = load_threshold()
    alignments = []
    
    new_texts = {c.id: c.text for c in new_clauses}
    used_new = set()
    
    for old_c in old_clauses:
        if not new_texts:
            alignments.append(ClauseAlignment(
                old_clause=old_c,
                new_clause=None,
                match_score=0.0,
                status="DELETED"
            ))
            continue
            
        choices = {k: v for k, v in new_texts.items() if k not in used_new}
        if not choices:
            alignments.append(ClauseAlignment(
                old_clause=old_c,
                new_clause=None,
                match_score=0.0,
                status="DELETED"
            ))
            continue
            
        match = process.extractOne(
            old_c.text, 
            choices, 
            scorer=fuzz.token_sort_ratio
        )
        
        if match and match[1] >= threshold:
            best_new_text, score, best_new_id = match
            matched_new_c = next(c for c in new_clauses if c.id == best_new_id)
            status = "UNCHANGED" if score == 100.0 else "MODIFIED"
            alignments.append(ClauseAlignment(
                old_clause=old_c,
                new_clause=matched_new_c,
                match_score=score,
                status=status
            ))
            used_new.add(best_new_id)
        else:
            alignments.append(ClauseAlignment(
                old_clause=old_c,
                new_clause=None,
                match_score=0.0 if not match else match[1],
                status="DELETED"
            ))
            
    for new_c in new_clauses:
        if new_c.id not in used_new:
            alignments.append(ClauseAlignment(
                old_clause=None,
                new_clause=new_c,
                match_score=0.0,
                status="ADDED"
            ))
            
    return alignments
