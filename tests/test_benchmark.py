import random

import pytest

from analysis.models import Clause, ClauseAlignment
from analysis.aligner import align_clauses_hungarian
from analysis.segmenter import segment_text
from benchmark.corpus import Unit, render, units_from_text
from benchmark.perturb import (format_like, make_variant, parse_value, truth_of,
                               value_matches, _indian_group)
from benchmark.score import (compare_sets, parse_raw_number, predicted_sets, prf,
                             score_variant, summarise)
from benchmark.systems import difflib_baseline

DOC = """RESERVE BANK OF INDIA circular preamble text that has no clause marker.
1. Applicability This circular shall apply to all scheduled commercial banks in India.
2. Provisioning Banks shall maintain a provision of not less than 15 per cent of exposure.
2.1 The limit of Rs. 1,00,000 applies to each borrower and shall be reviewed every 6 months.
3. Effective date These instructions come into effect from March 31, 2026 for all entities.
(a) Regulated entities may report the position within 30 days of the end of each quarter.
4. Repeal The earlier circular on this subject stands withdrawn with immediate effect now."""


def doc():
    return {"id": "t", "source": "RBI", "units": units_from_text(DOC)}


def donors():
    return units_from_text("1. A donor clause from another circular that is long enough to plant here.")


# --- metric functions -------------------------------------------------------
def test_prf_basic():
    r = prf(3, 1, 2)
    assert r["precision"] == pytest.approx(0.75)
    assert r["recall"] == pytest.approx(0.6)
    assert r["f1"] == pytest.approx(2 * 0.75 * 0.6 / 1.35)


def test_prf_empty_is_none_not_zero():
    r = prf(0, 0, 0)
    assert r["precision"] is None and r["recall"] is None and r["f1"] is None


def test_prf_no_predictions():
    r = prf(0, 0, 4)
    assert r["precision"] is None and r["recall"] == 0.0 and r["f1"] == 0.0


def test_compare_sets():
    assert compare_sets({1, 2, 3}, {2, 3, 4, 5}) == (2, 1, 2)


def test_parse_raw_number():
    assert parse_raw_number("₹1,00,000") == 100000.0
    assert parse_raw_number("15 per cent") == 15.0
    assert parse_raw_number("no number") is None


# --- planting edits -----------------------------------------------------------
def test_units_round_trip():
    units = doc()["units"]
    again = units_from_text(render(units))
    assert [(u.cid, u.text) for u in again] == [(u.cid, u.text) for u in units]


def test_value_matches_needs_unit_or_currency():
    found = [m.group(0).strip() for m in value_matches("clause 2.1 of 2024 needs 15 per cent and Rs. 1,00,000")]
    assert found == ["15 per cent", "Rs. 1,00,000"]


def test_format_like_keeps_style():
    assert format_like(6.5, "5.75") == "6.50"
    assert format_like(150000, "1,00,000") == "1,50,000"
    assert _indian_group("12345678") == "1,23,45,678"
    assert parse_value("1,50,000") == 150000


@pytest.mark.parametrize("seed", range(25))
def test_variant_truth_is_consistent(seed):
    v = make_variant(doc(), donors(), random.Random(seed), n_edits=4)
    t = truth_of(v)
    new_c = segment_text(render(v["new"]))
    assert len(new_c) == len(v["new"])           # segmenter sees the planted units
    for e in v["edits"]:
        if e["type"] == "number":
            j = next(j for j, u in enumerate(v["new"]) if u.src == e["old_index"])
            assert (j, e["old_value"], e["new_value"]) in t["numeric"]
            assert e["old_value"] != e["new_value"]
    # every old clause is either paired or deleted, exactly once
    paired = [i for i, _ in t["pairs"]]
    deleted = [e[1] for e in t["events"] if e[0] == "DELETED"]
    assert sorted(paired + deleted) == list(range(len(v["old"])))
    # harmless clauses really are unchanged
    for j in t["harmless_new"]:
        assert v["new"][j].text == v["old"][v["new"][j].src].text


def test_perfect_prediction_scores_one():
    v = make_variant(doc(), donors(), random.Random(3), n_edits=4)
    t = truth_of(v)
    pred = {"pairs": set(t["pairs"]), "events": set(t["events"]), "numeric": set(t["numeric"]), "by_new": {}}
    s = summarise(score_variant(pred, t))
    assert s["alignment"]["f1"] == 1.0
    assert s["change_detection"]["f1"] == 1.0
    assert s["harmless_false_alarm_rate"] in (0.0, None)


# --- systems ------------------------------------------------------------------
def _clauses(texts):
    return [Clause(id="a", heading=None, text=t, depth=3, page_hint=0) for t in texts]


def test_hungarian_handles_duplicate_ids_and_moves():
    old = _clauses(["alpha clause about capital adequacy ratios", "beta clause about reporting timelines",
                    "gamma clause about penalties for delay"])
    new = [old[2], old[0], old[1]]  # same objects' texts, reordered, all with id "a"
    new = _clauses([c.text for c in new])
    al = align_clauses_hungarian(old, new, method="fuzzy", threshold=50)
    p = predicted_sets(al, old, new)
    assert p["pairs"] == {(0, 1), (1, 2), (2, 0)}
    assert all(a.status == "UNCHANGED" for a in al)


def test_difflib_baseline_marks_insert():
    old = _clauses(["one", "two"])
    new = _clauses(["one", "new", "two"])
    p = predicted_sets(difflib_baseline(old, new), old, new)
    assert p["pairs"] == {(0, 0), (1, 2)}
    assert ("ADDED", None, 1) in p["events"]


def test_value_matches_ignores_rs_inside_words():
    assert value_matches("institutional investors. 2 Circular ref") == []
    assert value_matches("other Financial Sector Regulators5, as per record") == []
