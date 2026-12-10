"""Load real circulars and turn them into lists of clauses ("units").

A unit is one clause as the analyser's own segmenter splits it. The benchmark
plants edits at unit level and renders units back to text, one clause per
line, so the analyser re-segments the text into exactly the same units. This
means segmentation itself is NOT measured by the benchmark: it measures
alignment and change extraction given the analyser's segmentation.
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from analysis.segmenter import segment_text

ROOT = Path(__file__).resolve().parents[1]
CIRCULAR_DIR = ROOT / "data" / "circulars"

_ROMAN = re.compile(r"^[ivxlcdm]+$")
_UPPER_ROMAN = re.compile(r"^[IVXLCDM]+$")


@dataclass
class Unit:
    cid: str          # clause id as the segmenter reports it ("3.1", "a", "para_1")
    depth: int
    text: str
    src: int = -1     # index of the unit in the ORIGINAL (old) document; -1 = planted
    tags: List[str] = field(default_factory=list)


def marker(u: Unit) -> str:
    """Line prefix that makes the segmenter produce this unit's id again."""
    cid = u.cid
    if cid.startswith("para_"):
        return ""
    if re.fullmatch(r"\d+(\.\d+){1,2}", cid):
        return cid + " "
    if cid.isdigit():
        return cid + ". "
    if len(cid) == 1 and cid.islower():
        return f"({cid}) "
    if _ROMAN.match(cid):
        return f"({cid}) "
    if _UPPER_ROMAN.match(cid):
        return cid + ". "
    raise ValueError(f"unknown clause id format: {cid!r}")


def render(units: List[Unit]) -> str:
    return "\n".join(marker(u) + u.text for u in units)


def units_from_text(text: str) -> List[Unit]:
    units = [Unit(c.id, c.depth, c.text) for c in segment_text(text)]
    for i, u in enumerate(units):
        u.src = i
    return units


def load_text(entry: dict) -> str:
    path = CIRCULAR_DIR / f"{entry['id']}.{entry.get('format', 'pdf')}"
    if entry.get("format") == "txt":
        return path.read_text(encoding="utf-8")
    from ingestion.parser import parse_pdf
    return parse_pdf(str(path)).full_text


def load_corpus(min_units: int = 2) -> List[dict]:
    """Every downloaded circular with at least `min_units` clauses.
    Scanned PDFs with no text layer are skipped (and listed)."""
    manifest = json.loads((CIRCULAR_DIR / "manifest.json").read_text(encoding="utf-8"))
    docs = []
    for entry in manifest:
        units = units_from_text(load_text(entry))
        if len(units) < min_units:
            print(f"skipping {entry['id']}: {len(units)} clauses (no text layer?)")
            continue
        # Units must survive a render -> segment round trip unchanged.
        again = units_from_text(render(units))
        if [(u.cid, u.text) for u in again] != [(u.cid, u.text) for u in units]:
            print(f"skipping {entry['id']}: clauses do not round-trip")
            continue
        docs.append({"id": entry["id"], "source": entry["source"],
                     "title": entry.get("title", ""), "units": units})
    return docs
