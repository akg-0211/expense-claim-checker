import csv
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

OVER_LIMIT_TOLERANCE_PCT = 10     # limit se kitna % upar tak "human" ke paas jaayega
RECEIPT_REQUIRED_ABOVE = 500      # isse upar receipt zaroori


def load_limits(path=DATA_DIR / "limits.csv"):
    limits = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            limits[(row["grade"], row["expense_type"])] = int(row["limit"])
    return limits


LIMITS = load_limits()


def decide(grade, expense_type, amount, has_receipt, purpose_clear,
           is_duplicate=False, prohibited=False):
    """Returns (decision, reason). decision: 'approve' | 'reject' | 'human'."""
    if not isinstance(amount, (int, float)) or amount <= 0:
        return "human", f"invalid amount: {amount}"

    key = (grade, expense_type)
    if key not in LIMITS:
        return "human", f"unknown grade/type: {grade}/{expense_type}"
    limit = LIMITS[key]

    # --- reject ---
    if prohibited:
        return "reject", "prohibited expense (personal/alcohol)"
    if is_duplicate:
        return "reject", "duplicate claim"
    if limit == 0:
        return "reject", f"{expense_type} not allowed for {grade}"
    # integer math, float 1.1 ka rounding error se bachne ke liye
    if amount * 100 > limit * (100 + OVER_LIMIT_TOLERANCE_PCT):
        return "reject", f"amount {amount} exceeds limit {limit} by more than {OVER_LIMIT_TOLERANCE_PCT}%"

    # --- human ---
    if amount > limit:
        return "human", f"amount {amount} slightly over limit {limit}"
    if amount > RECEIPT_REQUIRED_ABOVE and not has_receipt:
        return "human", "receipt missing"
    if not purpose_clear:
        return "human", "purpose unclear"

    return "approve", f"within limit {limit}, receipt ok, purpose clear"