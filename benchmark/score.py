"""Turn a system's output into sets comparable with the planted truth, and
compute precision / recall / F1. All metrics are micro-averaged: counts are
summed over every variant before dividing."""
import re
from collections import Counter
from typing import Dict, Iterable, List, Optional, Tuple

from analysis.models import Clause, ClauseAlignment

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def parse_raw_number(raw: str) -> Optional[float]:
    m = _NUM.search(raw or "")
    return float(m.group(0).replace(",", "")) if m else None


def prf(tp: int, fp: int, fn: int) -> Dict[str, Optional[float]]:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p is not None and r is not None and p + r else (0.0 if p == 0 or r == 0 else None)
    return {"precision": p, "recall": r, "f1": f, "tp": tp, "fp": fp, "fn": fn}


def compare_sets(pred: Iterable, truth: Iterable) -> Tuple[int, int, int]:
    pred, truth = set(pred), set(truth)
    return len(pred & truth), len(pred - truth), len(truth - pred)


def predicted_sets(alignments: List[ClauseAlignment], old: List[Clause], new: List[Clause]) -> Dict:
    """Index-based view of a system's alignments. Clauses are identified by
    object identity, so duplicate clause ids (common in real circulars) cannot
    be confused."""
    oi = {id(c): i for i, c in enumerate(old)}
    nj = {id(c): j for j, c in enumerate(new)}
    pairs, events, numeric, by_new = set(), set(), set(), {}
    for a in alignments:
        i = oi[id(a.old_clause)] if a.old_clause is not None else None
        j = nj[id(a.new_clause)] if a.new_clause is not None else None
        if i is not None and j is not None:
            pairs.add((i, j))
        if j is not None:
            by_new[j] = a
        if a.status == "MODIFIED":
            events.add(("MODIFIED", i, j))
        elif a.status == "DELETED":
            events.add(("DELETED", i, None))
        elif a.status == "ADDED":
            events.add(("ADDED", None, j))
        for nc in a.numeric_changes:
            numeric.add((j, parse_raw_number(nc.old_value), parse_raw_number(nc.new_value)))
    return {"pairs": pairs, "events": events, "numeric": numeric, "by_new": by_new}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def score_variant(pred: Dict, truth: Dict) -> Dict[str, Counter]:
    """Raw counts for one variant; sum these across variants, then call prf()."""
    c = Counter()
    for key in ("pairs", "events", "numeric"):
        tp, fp, fn = compare_sets(pred[key], truth[key])
        c[f"{key}_tp"] += tp
        c[f"{key}_fp"] += fp
        c[f"{key}_fn"] += fn
    for e in truth["events"]:
        t = truth["event_type"][e]
        c[f"recall_{t}_total"] += 1
        c[f"recall_{t}_hit"] += e in pred["events"]
    flagged_new = {e[2] for e in pred["events"] if e[2] is not None}
    deleted_old = {e[1] for e in pred["events"] if e[0] == "DELETED"}
    for j in truth["harmless_new"]:
        c["harmless_total"] += 1
        src_flagged = any(i in deleted_old for (i, jj) in truth["pairs"] if jj == j)
        c["harmless_flagged"] += (j in flagged_new) or src_flagged
    for (i, j, new_date) in truth["dates"]:
        c["date_total"] += 1
        a = pred["by_new"].get(j)
        if a is None or a.status != "MODIFIED":
            continue
        texts = [_norm(d.raw_text) for d in a.deadlines] + [_norm(d.parsed_date) for d in a.deadlines if d.parsed_date]
        c["date_extracted"] += any(_norm(new_date) in t for t in texts)
    return c


def summarise(c: Counter) -> Dict:
    out = {
        "alignment": prf(c["pairs_tp"], c["pairs_fp"], c["pairs_fn"]),
        "change_detection": prf(c["events_tp"], c["events_fp"], c["events_fn"]),
        "numeric_change": prf(c["numeric_tp"], c["numeric_fp"], c["numeric_fn"]),
        "recall_by_edit_type": {},
        "harmless_false_alarm_rate": (c["harmless_flagged"] / c["harmless_total"]) if c["harmless_total"] else None,
        "harmless_total": c["harmless_total"],
        "deadline_date_new_value_extracted": (c["date_extracted"] / c["date_total"]) if c["date_total"] else None,
        "date_total": c["date_total"],
    }
    for k in sorted(c):
        if k.startswith("recall_") and k.endswith("_total"):
            t = k[len("recall_"):-len("_total")]
            out["recall_by_edit_type"][t] = {"recall": c[f"recall_{t}_hit"] / c[k], "n": c[k]}
    return out
