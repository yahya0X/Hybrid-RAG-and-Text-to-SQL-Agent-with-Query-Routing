"""The answer-versus-rows check. Plain text matching, so these need no model."""
import pytest

from src.verifier.rows_check import MAX_ROWS_CHECKED, check_rows

LATE = [("R-0001", "other", "2026-07-02"), ("R-0002", "late", "2026-06-23"), ("R-0003", "other", "2026-06-14")]


def test_a_dropped_row_is_caught():
    c = check_rows("The late refunds are R-0001 and R-0003.", LATE, False)
    assert c.missing == ["R-0002"] and round(c.coverage, 2) == 0.67


def test_a_complete_list_passes():
    c = check_rows("R-0001, R-0002 and R-0003 were late.", LATE, False)
    assert c.missing == [] and c.coverage == 1


@pytest.mark.parametrize("value, written", [
    (215124.5, "The total was $215,124.50."),
    (206.0149883990719, "The average order is $206.01."),
    (206.0149883990719, "The average order is about $206."),
    (29894.0, "Revenue was $29,894.00."),
    (3, "There are three camping products."),
    (0, "No refunds were issued that late."),
    (0, "0 refunds broke the rule."),
])
def test_numbers_match_however_they_are_written(value, written):
    assert check_rows(written, [(value,)], False).missing == []


def test_a_wrong_number_is_caught():
    assert check_rows("There were 45 refunds.", [(4,)], False).missing == ["4"]


def test_a_citation_number_is_not_the_answer():
    # "[1]" is a source marker, not the count 1
    assert check_rows("A refund needs approval [1].", [(1,)], False).missing == ["1"]


def test_every_value_of_a_single_row_is_checked():
    assert check_rows("The US has the most customers.", [("US", 61)], False).missing == ["61"]
    assert check_rows("The US has the most customers, 61.", [("US", 61)], False).missing == []


def test_dates_and_underscored_words_can_be_written_naturally():
    assert check_rows("Issued on August 3, 2026.", [("2026-08-03",)], False).missing == []
    assert check_rows("Most refunds were for the wrong item.", [("wrong_item",)], False).missing == []


@pytest.mark.parametrize("rows, truncated", [
    ([], False),                                                   # nothing returned
    ([(f"R-{i}",) for i in range(MAX_ROWS_CHECKED + 1)], False),   # too long to list in four sentences
    ([("R-1",), ("R-2",)], True),                                  # cut at the row limit
])
def test_results_that_cannot_be_checked_are_skipped(rows, truncated):
    c = check_rows("Some answer.", rows, truncated)
    assert c.checked == [] and c.coverage is None
