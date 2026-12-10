from typing import List
from rapidfuzz import process, fuzz
import yaml
from analysis.models import Clause, ClauseAlignment

def _matching_config() -> dict:
    try:
        with open('config.yaml', 'r') as f:
            return (yaml.safe_load(f) or {}).get('fuzzy_matching', {}) or {}
    except Exception:
        return {}


def load_threshold() -> float:
    return float(_matching_config().get('threshold', 72.0))


def load_method() -> str:
    return str(_matching_config().get('method', 'greedy'))


def align_clauses(old_clauses: List[Clause], new_clauses: List[Clause]) -> List[ClauseAlignment]:
    """Align clauses with the method set in config.yaml (fuzzy_matching.method:
    'hungarian' or 'greedy'; fuzzy_matching.threshold)."""
    method, threshold = load_method(), load_threshold()
    if method == 'hungarian':
        return align_clauses_hungarian(old_clauses, new_clauses, method='fuzzy', threshold=threshold)
    return align_clauses_greedy(old_clauses, new_clauses, threshold)


def align_clauses_greedy(old_clauses: List[Clause], new_clauses: List[Clause],
                         threshold: float = 72.0) -> List[ClauseAlignment]:
    """Greedy matching: each old clause, in order, takes its best remaining new
    clause. New clauses are tracked by position, not by clause id: real
    circulars repeat ids such as "(a)" or "1." across sections, and keying by
    id let later clauses overwrite earlier ones (found by the benchmark)."""
    alignments = []
    used_new = set()

    for old_c in old_clauses:
        choices = {j: c.text for j, c in enumerate(new_clauses) if j not in used_new}
        if not choices:
            alignments.append(ClauseAlignment(old_clause=old_c, new_clause=None,
                                              match_score=0.0, status="DELETED"))
            continue

        match = process.extractOne(old_c.text, choices, scorer=fuzz.token_sort_ratio)

        if match and match[1] >= threshold:
            _, score, j = match
            matched_new_c = new_clauses[j]
            status = "UNCHANGED" if matched_new_c.text == old_c.text else "MODIFIED"
            alignments.append(ClauseAlignment(old_clause=old_c, new_clause=matched_new_c,
                                              match_score=score, status=status))
            used_new.add(j)
        else:
            alignments.append(ClauseAlignment(old_clause=old_c, new_clause=None,
                                              match_score=0.0 if not match else match[1],
                                              status="DELETED"))

    for j, new_c in enumerate(new_clauses):
        if j not in used_new:
            alignments.append(ClauseAlignment(old_clause=None, new_clause=new_c,
                                              match_score=0.0, status="ADDED"))

    return alignments


# ---------------------------------------------------------------------------
# Alternative: global one-to-one matching (Hungarian assignment).
# The greedy matcher above takes each old clause in order and grabs its best
# remaining match, so an early clause can steal the partner of a later one.
# These variants score every old/new pair first, then pick the set of pairs
# with the highest total score. Compared in scripts/run_benchmark.py.
# ---------------------------------------------------------------------------
def _score_matrix(old_clauses: List[Clause], new_clauses: List[Clause], method: str):
    import numpy as np
    old_t = [c.text for c in old_clauses]
    new_t = [c.text for c in new_clauses]
    if method == "fuzzy":
        from rapidfuzz.process import cdist
        return np.asarray(cdist(old_t, new_t, scorer=fuzz.token_sort_ratio), dtype=float)
    if method == "tfidf":
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        m = vec.fit_transform(old_t + new_t)
        return 100.0 * cosine_similarity(m[:len(old_t)], m[len(old_t):])
    raise ValueError(f"unknown method {method!r}")


def align_clauses_hungarian(old_clauses: List[Clause], new_clauses: List[Clause],
                            method: str = "fuzzy", threshold: float = 72.0) -> List[ClauseAlignment]:
    """One-to-one clause alignment that maximises the total similarity.
    method: 'fuzzy' (RapidFuzz token_sort_ratio) or 'tfidf' (character n-gram
    TF-IDF cosine x 100). Pairs scoring below `threshold` are left unmatched."""
    from scipy.optimize import linear_sum_assignment
    alignments: List[ClauseAlignment] = []
    matched_old, matched_new = set(), set()
    if old_clauses and new_clauses:
        scores = _score_matrix(old_clauses, new_clauses, method)
        rows, cols = linear_sum_assignment(scores, maximize=True)
        for i, j in zip(rows, cols):
            s = float(scores[i, j])
            if s < threshold:
                continue
            o, n = old_clauses[i], new_clauses[j]
            alignments.append(ClauseAlignment(
                old_clause=o, new_clause=n, match_score=s,
                status="UNCHANGED" if o.text == n.text else "MODIFIED"))
            matched_old.add(i)
            matched_new.add(j)
    for i, o in enumerate(old_clauses):
        if i not in matched_old:
            alignments.append(ClauseAlignment(old_clause=o, new_clause=None, match_score=0.0, status="DELETED"))
    for j, n in enumerate(new_clauses):
        if j not in matched_new:
            alignments.append(ClauseAlignment(old_clause=None, new_clause=n, match_score=0.0, status="ADDED"))
    return alignments
