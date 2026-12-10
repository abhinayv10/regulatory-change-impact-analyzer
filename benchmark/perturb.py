"""Plant known edits in a real circular and record exactly what changed.

Every edit is chosen and logged by this script, so the expected answer for
each planted change is known without anyone labelling it. Edit types:

  number    a value with a unit changes (15 per cent -> 20 per cent)
  date      a calendar date moves (March 31, 2026 -> May 12, 2026)
  wording   a meaning-changing word swap (shall -> may, not less than -> not more than)
  added     a clause taken from a different circular is inserted
  deleted   a clause is removed
  moved     a clause moves elsewhere, text unchanged       (harmless: should NOT be flagged)
  renumber  clauses after an insertion get new numbers       (harmless: should NOT be flagged)
"""
import copy
import datetime as dt
import random
import re
from typing import Dict, List, Optional, Tuple

from benchmark.corpus import Unit

# Numbers with a unit a compliance officer would care about. Deliberately
# broader than the analyser's own pattern (e.g. "Rs." and Indian digit
# grouping), so recall reflects what real circulars contain.
NUM_RE = re.compile(
    r"(?P<pre>(?:(?<![A-Za-z])Rs\.?|₹|(?<![A-Za-z])INR)\s?)?(?P<num>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?P<post>\s*(?:%|per\s?cent|percentage points|crores?|lakhs?|(?:working\s)?days?|"
    r"months?|years?|weeks?|bps|basis points)\b)?",
    re.IGNORECASE,
)
# (?<![A-Za-z]) stops "rs" at the end of words like "investors" being read as a
# rupee sign; an earlier version planted edits on footnote numbers that way.
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
DATE_RE = re.compile(r"\b(?P<m>" + "|".join(MONTHS) + r")\s+(?P<d>\d{1,2}),\s+(?P<y>\d{4})\b")

# Words just before a date that make it a compliance deadline or effective
# date, as opposed to a reference ("circular dated May 26, 2025"). Used only to
# decide which planted date changes the deadline list is expected to show.
DEADLINE_CONTEXT_RE = re.compile(
    r"(?:on or before|not later than|no later than|by|before|till|until|from|extended to|"
    r"effect from|effective from|effective|w\.e\.f\.?)\s+(?:the\s+)?$", re.IGNORECASE)

WORDING_SWAPS = [
    (r"\bnot less than\b", "not more than"),
    (r"\bnot more than\b", "not less than"),
    (r"\bshall not\b", "may"),
    (r"\bshall\b", "may"),
    (r"\bmay\b", "shall"),
    (r"\bmandatory\b", "optional"),
    (r"\bminimum\b", "maximum"),
    (r"\bmaximum\b", "minimum"),
    (r"\bwithin\b", "after"),
    (r"\bprohibited\b", "permitted"),
    (r"\bat least\b", "at most"),
]

EDIT_TYPES = ["number", "date", "wording", "added", "deleted", "moved"]
MIN_LEN = 40  # only edit clauses long enough to be real provisions


def value_matches(text: str) -> List[re.Match]:
    """Numbers that carry a unit or a currency sign."""
    return [m for m in NUM_RE.finditer(text) if m.group("pre") or m.group("post")]


def parse_value(s: str) -> float:
    return float(s.replace(",", ""))


def _indian_group(int_part: str) -> str:
    if len(int_part) <= 3:
        return int_part
    head, tail = int_part[:-3], int_part[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def format_like(value: float, original: str) -> str:
    """Format `value` with the same decimals and digit grouping as `original`."""
    decimals = len(original.split(".")[1]) if "." in original else 0
    s = f"{value:.{decimals}f}"
    if "," in original:
        int_part, _, frac = s.partition(".")
        s = _indian_group(int_part) + (("." + frac) if frac else "")
    return s


def new_value(rng: random.Random, old: float, is_percent: bool) -> float:
    for _ in range(20):
        if is_percent:
            v = old + rng.choice([-2, -1, -0.5, -0.25, 0.25, 0.5, 1, 2, 5])
        else:
            v = old * rng.choice([0.5, 0.8, 1.25, 1.5, 2, 3])
            if old == int(old):
                v = round(v)
        if v > 0 and v != old:
            return v
    return old + 1


def leading_int(cid: str) -> Optional[int]:
    m = re.match(r"^(\d+)", cid)
    return int(m.group(1)) if m else None


def renumber_cid(cid: str, shift: int) -> str:
    n = leading_int(cid)
    return cid if n is None else str(n + shift) + cid[len(str(n)):]


def _plant_number(u: Unit, rng: random.Random) -> Optional[dict]:
    ms = value_matches(u.text)
    if not ms:
        return None
    m = rng.choice(ms)
    old_s = m.group("num")
    is_pct = bool(m.group("post")) and re.search(r"%|cent|percentage", m.group("post"), re.I) is not None
    old_v = parse_value(old_s)
    new_v = new_value(rng, old_v, is_pct)
    new_s = format_like(new_v, old_s)
    if new_s == old_s:
        return None
    u.text = u.text[:m.start("num")] + new_s + u.text[m.end("num"):]
    return {"old_value": old_v, "new_value": parse_value(new_s),
            "old_raw": m.group(0).strip(), "new_raw": (m.group(0)[:m.start("num") - m.start()] + new_s
                                                       + m.group(0)[m.end("num") - m.start():]).strip()}


def _plant_date(u: Unit, rng: random.Random) -> Optional[dict]:
    ms = list(DATE_RE.finditer(u.text))
    if not ms:
        return None
    m = rng.choice(ms)
    try:
        d = dt.date(int(m.group("y")), MONTHS.index(m.group("m")) + 1, int(m.group("d")))
    except ValueError:
        return None
    nd = d + dt.timedelta(days=rng.choice([-1, 1]) * rng.randint(7, 120))
    new_s = f"{MONTHS[nd.month - 1]} {nd.day}, {nd.year}"
    before = u.text[max(0, m.start() - 40):m.start()]
    u.text = u.text[:m.start()] + new_s + u.text[m.end():]
    return {"old_date": m.group(0), "new_date": new_s,
            "deadline_context": bool(DEADLINE_CONTEXT_RE.search(before))}


def _plant_wording(u: Unit, rng: random.Random) -> Optional[dict]:
    options = [(p, r) for p, r in WORDING_SWAPS if re.search(p, u.text)]
    if not options:
        return None
    p, r = rng.choice(options)
    m = rng.choice(list(re.finditer(p, u.text)))
    old = m.group(0)
    u.text = u.text[:m.start()] + r + u.text[m.end():]
    return {"old": old, "new": r}


def make_variant(doc: dict, donors: List[Unit], rng: random.Random,
                 n_edits: int = 4) -> Dict:
    """Return {'old': units, 'new': units, 'edits': [...]} for one variant.

    `donors` are clauses from OTHER circulars, used for planted insertions.
    """
    old = [copy.deepcopy(u) for u in doc["units"]]
    new = [copy.deepcopy(u) for u in old]
    edits = []
    touched = set()  # old indices already edited (one edit per clause)

    def pick(pred) -> Optional[int]:
        cands = [j for j, u in enumerate(new)
                 if u.src >= 0 and u.src not in touched and len(u.text) >= MIN_LEN
                 and not u.cid.startswith("para_") and pred(u)]
        return rng.choice(cands) if cands else None

    types = EDIT_TYPES[:]
    rng.shuffle(types)
    for et in types:
        if len(edits) >= n_edits:
            break
        if et in ("number", "date", "wording"):
            finder = {"number": lambda u: bool(value_matches(u.text)),
                      "date": lambda u: bool(DATE_RE.search(u.text)),
                      "wording": lambda u: any(re.search(p, u.text) for p, _ in WORDING_SWAPS)}[et]
            j = pick(finder)
            if j is None:
                continue
            fn = {"number": _plant_number, "date": _plant_date, "wording": _plant_wording}[et]
            detail = fn(new[j], rng)
            if detail is None:
                continue
            new[j].tags.append(et)
            touched.add(new[j].src)
            edits.append({"type": et, "old_index": new[j].src, **detail})
        elif et == "deleted":
            j = pick(lambda u: True)
            if j is None:
                continue
            touched.add(new[j].src)
            edits.append({"type": "deleted", "old_index": new[j].src, "cid": new[j].cid})
            del new[j]
        elif et == "moved":
            j = pick(lambda u: True)
            if j is None or len(new) < 3:
                continue
            u = new.pop(j)
            lo = 1 if new and new[0].cid.startswith("para_") else 0
            k = rng.choice([x for x in range(lo, len(new) + 1) if x != j] or [lo])
            new.insert(k, u)
            u.tags.append("moved")
            touched.add(u.src)
            edits.append({"type": "moved", "old_index": u.src, "from": j, "to": k})
        elif et == "added":
            donor = rng.choice([d for d in donors if len(d.text) >= MIN_LEN])
            pos = rng.randint(1, len(new))  # never before the preamble
            nxt = next((leading_int(u.cid) for u in new[pos:] if leading_int(u.cid)), None)
            renumbered = 0
            if nxt is not None:
                # Real amendments insert a clause and renumber the ones after it.
                for u in new[pos:]:
                    if leading_int(u.cid) is not None and leading_int(u.cid) >= nxt:
                        u.cid = renumber_cid(u.cid, 1)
                        if u.src >= 0 and "renumber" not in u.tags:
                            u.tags.append("renumber")
                            renumbered += 1
                cid = str(nxt)
            else:
                last = max((leading_int(u.cid) or 0) for u in new)
                cid = str(last + 1)
            added = Unit(cid, 1, donor.text, src=-1, tags=["added"])
            new.insert(pos, added)
            edits.append({"type": "added", "position": pos, "cid": cid,
                          "renumbered_clauses": renumbered})
    return {"old": old, "new": new, "edits": edits}


# ---------------------------------------------------------------------------
# Ground truth derived from a variant
# ---------------------------------------------------------------------------
def truth_of(variant: Dict) -> Dict:
    old, new = variant["old"], variant["new"]
    pairs = {(u.src, j) for j, u in enumerate(new) if u.src >= 0}
    kept = {u.src for u in new if u.src >= 0}
    events = set()
    event_type = {}
    for j, u in enumerate(new):
        if u.src < 0:
            events.add(("ADDED", None, j))
            event_type[("ADDED", None, j)] = "added"
        elif u.text != old[u.src].text:
            e = ("MODIFIED", u.src, j)
            events.add(e)
            event_type[e] = next(t for t in u.tags if t in ("number", "date", "wording"))
    for i in range(len(old)):
        if i not in kept:
            events.add(("DELETED", i, None))
            event_type[("DELETED", i, None)] = "deleted"
    harmless = {j for j, u in enumerate(new)
                if u.src >= 0 and u.text == old[u.src].text and set(u.tags) & {"moved", "renumber"}}
    numeric = set()
    dates = []
    for e in variant["edits"]:
        j = next((k for k, u in enumerate(new) if u.src == e.get("old_index")), None)
        if e["type"] == "number":
            numeric.add((j, e["old_value"], e["new_value"]))
        elif e["type"] == "date" and e.get("deadline_context"):
            dates.append((e["old_index"], j, e["new_date"]))
    return {"pairs": pairs, "events": events, "event_type": event_type,
            "harmless_new": harmless, "numeric": numeric, "dates": dates}
