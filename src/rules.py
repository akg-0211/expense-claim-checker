import csv
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

OVER_LIMIT_TOLERANCE_PCT = 10     # limit se kitna % upar tak "human" ke paas jaayega
RECEIPT_REQUIRED_ABOVE = 500      # isse upar receipt zaroori

# flag -> reason text. Policy docs ke rules yahin ek jagah hain.
REJECT_FLAGS = {
    "prohibited_item": "prohibited item (alcohol/tobacco/gambling/fines/personal)",
    "not_allowed_item": "not reimbursable (IT-issued device / hotel extras / stay with family)",
    "duplicate": "duplicate claim",
}
HUMAN_FLAGS = {
    "guest_list_missing": "guest list missing",
    "mixed_bill": "mixed bill (prohibited + allowed items)",
    "too_old": "claim older than 30 days",
    "lost_receipt_declaration": "receipt lost, declaration given",
    "prior_approval_missing": "prior approval needed but not shown",
    "items_without_prices": "multiple items without separate prices",
}

def load_limits(path=DATA_DIR / "limits.csv"):
    limits = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            limits[(row["grade"], row["expense_type"])] = int(row["limit"])
    return limits

LIMITS = load_limits()

def decide(grade, expense_type, amount, has_receipt, purpose_clear, flags=()):
    """Returns (decision, reason). decision: 'approve' | 'reject' | 'human'.
    Precedence: reject > human > approve."""
    flags = set(flags)
    unknown = flags - REJECT_FLAGS.keys() - HUMAN_FLAGS.keys()
    if unknown:
        raise ValueError(f"unknown flags: {sorted(unknown)}")

    reject = [REJECT_FLAGS[f] for f in sorted(flags & REJECT_FLAGS.keys())]
    human = [HUMAN_FLAGS[f] for f in sorted(flags & HUMAN_FLAGS.keys())]

    if not isinstance(amount, (int, float)) or amount <= 0:
        human.append(f"invalid amount: {amount}")
    else:
        limit = LIMITS.get((grade, expense_type))
        if limit is None:
            human.append(f"unknown grade/type: {grade}/{expense_type}")
        elif limit == 0:
            reject.append(f"{expense_type} not allowed for {grade}")
        # integer math, float 1.1 ke rounding error se bachne ke liye
        elif amount * 100 > limit * (100 + OVER_LIMIT_TOLERANCE_PCT):
            reject.append(f"amount {amount} exceeds limit {limit} by more than {OVER_LIMIT_TOLERANCE_PCT}%")
        elif amount > limit:
            human.append(f"amount {amount} slightly over limit {limit}")

        if amount > RECEIPT_REQUIRED_ABOVE and not has_receipt:
            human.append("receipt missing")

    if not purpose_clear:
        human.append("purpose unclear")

    if reject:
        return "reject", "; ".join(reject)
    if human:
        return "human", "; ".join(human)
    return "approve", "within limit, receipt ok, purpose clear"