"""Regression tests for the two bugs found by the planted-edit benchmark."""
from analysis.aligner import align_clauses_greedy
from analysis.differ import process_alignment
from analysis.models import Clause, ClauseAlignment

LONG = ("Every regulated entity shall maintain a provision of not less than 15 per cent of the "
        "outstanding exposure on such accounts, computed on a quarterly basis, and shall report the "
        "position to the supervisory department in the format prescribed by the Reserve Bank from time to time.")


def _c(cid, text):
    return Clause(id=cid, heading=None, text=text, depth=3, page_hint=0)


def test_single_number_change_in_long_clause_is_modified():
    a = ClauseAlignment(_c("1", LONG), _c("1", LONG.replace("15 per cent", "20 per cent")), 99.0, "MODIFIED")
    process_alignment(a)
    assert a.status == "MODIFIED"
    assert [(n.old_value, n.new_value) for n in a.numeric_changes] == [("15 per cent", "20 per cent")]


def test_whitespace_only_change_is_unchanged():
    a = ClauseAlignment(_c("1", LONG), _c("1", LONG.replace(" ", "  ", 3)), 99.0, "MODIFIED")
    process_alignment(a)
    assert a.status == "UNCHANGED"


def test_greedy_aligner_keeps_clauses_with_repeated_ids():
    old = [_c("a", "first section obligation about capital buffers and their computation"),
           _c("a", "second section obligation about reporting timelines to the regulator")]
    new = [_c("a", t.text) for t in old]
    al = align_clauses_greedy(old, new, threshold=72)
    pairs = {(id(x.old_clause), id(x.new_clause)) for x in al if x.old_clause and x.new_clause}
    assert pairs == {(id(old[0]), id(new[0])), (id(old[1]), id(new[1]))}
    assert all(x.status == "UNCHANGED" for x in al)


# --- reading values (second round of fixes) -----------------------------------
from analysis.differ import extract_deadlines, extract_regulatory_numbers, match_numeric_changes


def test_indian_digit_grouping_and_currency_prefixes():
    vals = [(x["value"], x["unit"]) for x in extract_regulatory_numbers(
        "a limit of ₹20,000 Crore, Rs. 1,00,000 per account and INR 5 crore in total")]
    assert vals == [(20000.0, "crore"), (100000.0, "₹"), (5.0, "crore")]


def test_bare_numbers_still_ignored():
    assert extract_regulatory_numbers("clause 2.1 of the 2024 circular, item 1,234") == []


def test_amount_change_reports_full_values():
    old = extract_regulatory_numbers("the overall limit of ₹20,000 Crore for the industry")
    new = extract_regulatory_numbers("the overall limit of ₹40,000 Crore for the industry")
    ch = match_numeric_changes(old, new, "1")
    assert [(c.old_value, c.new_value) for c in ch] == [("₹20,000 Crore", "₹40,000 Crore")]


def test_deadline_dates_after_trigger_phrases():
    got = [d.parsed_date for d in extract_deadlines(
        "Entities shall comply on or before March 31, 2026; the timeline is extended to June 30, 2027.", "1")]
    assert got == ["March 31, 2026", "June 30, 2027"]


def test_reference_dates_are_not_deadlines():
    assert extract_deadlines("as specified in the Master Circular dated May 26, 2025", "1") == []


def test_effective_date_not_duplicated():
    got = [d.parsed_date for d in extract_deadlines("with effect from April 1, 2026", "1") if d.parsed_date]
    assert got == ["April 1, 2026"]


def test_working_days_are_read():
    old = extract_regulatory_numbers("decide on the approval within 15 working days of receipt")
    new = extract_regulatory_numbers("decide on the approval within 8 working days of receipt")
    assert [(x["value"], x["unit"]) for x in old] == [(15.0, "days")]
    ch = match_numeric_changes(old, new, "1")
    assert [(c.old_value, c.new_value, c.direction) for c in ch] == [("15 working days", "8 working days", "TIGHTENING")]
