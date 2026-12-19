"""Tests for decide() in src/rules.py.

Only decide() is tested: it is plain Python, so these tests need no API key,
no network and no chroma_db folder. That is why they can run on GitHub.
"""
import pytest

from src.rules import decide


def d(grade, expense_type, amount, has_receipt=True, purpose_clear=True, flags=None):
    """Call decide() and return only the decision word."""
    out = decide(grade, expense_type, amount, has_receipt, purpose_clear, flags or [])
    if isinstance(out, tuple):
        return out[0]
    if isinstance(out, dict):
        return out.get("decision")
    return out


# --- the limit, and the 10% band above it -------------------------------

def test_well_under_limit_is_approved():
    assert d("G2", "meals", 500) == "approve"


def test_exactly_at_limit_is_approved():
    assert d("G2", "meals", 800) == "approve"


def test_just_over_limit_goes_to_human():
    assert d("G2", "meals", 850) == "human"


def test_exactly_110_percent_is_still_human():
    assert d("G2", "meals", 880) == "human"


def test_one_rupee_past_110_percent_is_rejected():
    assert d("G2", "meals", 881) == "reject"


def test_grade_changes_the_answer():
    assert d("G1", "meals", 700) == "reject"
    assert d("G3", "meals", 700) == "approve"


@pytest.mark.parametrize("expense_type,limit", [
    ("meals", 1000),
    ("travel", 12000),
    ("hotel", 5000),
    ("equipment", 20000),
    ("client_entertainment", 3000),
])
def test_every_expense_type_for_g3(expense_type, limit):
    assert d("G3", expense_type, limit) == "approve"
    assert d("G3", expense_type, limit * 2) == "reject"


def test_type_not_allowed_for_grade_is_rejected():
    assert d("G1", "client_entertainment", 100) == "reject"


# --- receipts and purpose -----------------------------------------------

def test_missing_receipt_above_500_goes_to_human():
    assert d("G3", "meals", 600, has_receipt=False) == "human"


def test_missing_receipt_at_500_is_still_approved():
    assert d("G3", "meals", 500, has_receipt=False) == "approve"


def test_unclear_purpose_goes_to_human():
    assert d("G3", "travel", 1000, purpose_clear=False) == "human"


# --- flags ---------------------------------------------------------------

@pytest.mark.parametrize("flag", ["prohibited_item", "not_allowed_item", "duplicate"])
def test_reject_flags(flag):
    assert d("G3", "meals", 100, flags=[flag]) == "reject"


@pytest.mark.parametrize("flag", [
    "guest_list_missing", "mixed_bill", "too_old",
    "lost_receipt_declaration", "prior_approval_missing", "items_without_prices",
])
def test_human_flags(flag):
    assert d("G3", "meals", 100, flags=[flag]) == "human"


def test_reject_flag_beats_human_flag():
    assert d("G3", "meals", 100, flags=["guest_list_missing", "duplicate"]) == "reject"


def test_unknown_flag_raises():
    with pytest.raises(ValueError):
        d("G3", "meals", 100, flags=["made_up_flag"])


# --- bad input ------------------------------------------------------------

@pytest.mark.parametrize("amount", [0, -50])
def test_invalid_amount_goes_to_human(amount):
    assert d("G3", "meals", amount) == "human"


def test_unknown_grade_goes_to_human():
    assert d("G9", "meals", 100) == "human"


def test_unknown_expense_type_goes_to_human():
    assert d("G3", "spaceship", 100) == "human"