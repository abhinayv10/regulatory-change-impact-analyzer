"""Systems compared on the benchmark. Each takes old/new text and returns
ClauseAlignment objects, after the analyser's own change extraction
(analysis.differ.process_alignment) has run on them."""
import difflib
from typing import Callable, Dict, List

from analysis import aligner as _aligner
from analysis.differ import process_alignment
from analysis.models import Clause, ClauseAlignment


def greedy_fuzzy(old: List[Clause], new: List[Clause], threshold: float) -> List[ClauseAlignment]:
    """Greedy RapidFuzz matching (the original method, duplicate-id bug fixed)."""
    return _aligner.align_clauses_greedy(old, new, threshold)


def hungarian_fuzzy(old, new, threshold):
    return _aligner.align_clauses_hungarian(old, new, method="fuzzy", threshold=threshold)


def hungarian_tfidf(old, new, threshold):
    return _aligner.align_clauses_hungarian(old, new, method="tfidf", threshold=threshold)


def difflib_baseline(old: List[Clause], new: List[Clause], threshold=None) -> List[ClauseAlignment]:
    """Simple baseline: line diff over clause texts (Python difflib). Equal runs
    are unchanged; replaced runs are paired in order as modified."""
    sm = difflib.SequenceMatcher(None, [c.text for c in old], [c.text for c in new], autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            out += [ClauseAlignment(old[i], new[j], 100.0, "UNCHANGED") for i, j in zip(range(i1, i2), range(j1, j2))]
            continue
        n = min(i2 - i1, j2 - j1) if tag == "replace" else 0
        out += [ClauseAlignment(old[i1 + k], new[j1 + k], 0.0, "MODIFIED") for k in range(n)]
        out += [ClauseAlignment(old[i], None, 0.0, "DELETED") for i in range(i1 + n, i2)]
        out += [ClauseAlignment(None, new[j], 0.0, "ADDED") for j in range(j1 + n, j2)]
    return out


SYSTEMS: Dict[str, Callable] = {
    "difflib_baseline": difflib_baseline,
    "greedy_fuzzy": greedy_fuzzy,
    "hungarian_fuzzy": hungarian_fuzzy,
    "hungarian_tfidf": hungarian_tfidf,
}


def run_system(name: str, old: List[Clause], new: List[Clause], threshold) -> List[ClauseAlignment]:
    alignments = SYSTEMS[name](old, new, threshold)
    for a in alignments:
        process_alignment(a)   # same change extraction for every system
    return alignments
