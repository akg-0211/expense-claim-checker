import csv
import random
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from src.rules import decide, LIMITS

SEED = 7                      # gen_claims.py ka seed 42 tha, ye alag hai
ROOT = Path(__file__).resolve().parent.parent
random.seed(SEED)

with open(ROOT / "data" / "employees.csv", newline="", encoding="utf-8") as f:
    EMPLOYEES = list(csv.DictReader(f))

# ------------------------------------------------ NAYE text pieces (past claims se alag)
PURPOSE_CLEAR = {
    "meals": [
        "Breakfast with vendor rep before audit",
        "Dinner at airport during layover",
        "Lunch for visiting auditors",
        "Late dinner after go-live support",
    ],
    "travel": [
        "Return flight to Kolkata after site commissioning",
        "Cab to airport 5am for client demo flight",
        "Rail fare Chennai-Bangalore for UAT",
        "Taxi to Pune site and back",
    ],
    "hotel": [
        "Stay near factory in Coimbatore for acceptance test",
        "Hotel in Gurgaon, annual planning offsite",
        "Room in Nagpur during plant shutdown support",
    ],
    "equipment": [
        "Standing desk converter",
        "Webcam for remote interviews",
        "Laptop stand and cooling pad",
        "Noise cancelling headphones for open office",
    ],
    "client_entertainment": [
        "Tea and snacks for visiting client delegation",
        "Hosted prospects for lunch after demo",
        "Farewell dinner for client project closure",
    ],
}
PURPOSE_NOT_ALLOWED_EQUIP = ["Company laptop swap, old one was slow", "Replacement phone for field work"]
PURPOSE_UNCLEAR = ["general", "as per call", "misc", "see manager mail"]

SHAPES = [
    "Reimbursement request: {purpose}; amount INR {amt}.",
    "{purpose} {amt}",
    "Hi, please process {purpose} ({amt} rupees). Thanks!",
    "{purpose} - Rs{amt}/-",
    "bhai {purpose} ka {amt} claim kar raha hu, dekh lena",
    "{amt} INR - {purpose}",
    "Submitting expense for {purpose}. It came to {amt}.",
]

FLAG_TEXT = {
    "guest_list_missing": ["Did not note who all attended."],
    "mixed_bill": ["Single bill for dinner plus drinks."],
    "too_old": ["Sorry, this is from last quarter, only submitting now."],
    "lost_receipt_declaration": ["Lost the invoice, signed declaration is enclosed."],
    "prior_approval_missing": {
        "hotel": ["Stayed 10 nights."],
        "default": ["Approval was not taken beforehand."],
    },
    "items_without_prices": ["Bought three accessories, only combined total available."],
    "prohibited_item": ["Bill includes two beers.", "Also paid a parking fine."],
    "not_allowed_item": {
        "hotel": ["Spa and minibar included in room bill."],
        "default": ["IT could not supply it so I bought it."],
    },
    "duplicate": ["Resubmission, original claim was sent last month."],
}
RECEIPT_YES = ["Invoice enclosed.", "Scanned bill uploaded.", "photo of bill is in the email"]
RECEIPT_NO = ["Couldn't get a bill.", "bill nahi mila", "No invoice available."]

# ------------------------------------------------ traps: past approved claims jaisa text, par galat amount/grade
TRAP_TEXT = {
    "meals": "Team lunch after sprint release. Total Rs {amt}. Receipt attached.",
    "client_entertainment": "Dinner with ClientCo procurement team, paid {amt} rs from my pocket. Guest list attached. receipt laga diya hai.",
    "hotel": "Hotel stay in Pune for client workshop - amt {amt}. Bill photo attached.",
    "travel": "Train tickets to Pune for project kickoff. Total Rs {amt}. Receipt attached.",
}

# ------------------------------------------------ scenarios (har line = 1 test claim)
# (kind, type, bucket_or_amount, intended, has_receipt, purpose_clear, flags, allowed_grades)
A, H, R = "approve", "human", "reject"
NOT_G1 = ["G2", "G3", "G4", "G5"]
SCENARIOS = [
    # ---- approve (10)
    ("normal", "meals", "low", A, True, True, [], None),
    ("normal", "travel", "low", A, True, True, [], None),
    ("normal", "hotel", "low", A, True, True, [], None),
    ("normal", "equipment", "low", A, True, True, [], None),
    ("normal", "client_entertainment", "low", A, True, True, [], NOT_G1),
    ("normal", "travel", "near", A, True, True, [], ["G5"]),
    ("normal", "equipment", "near", A, True, True, [], ["G3", "G4", "G5"]),
    ("boundary", "meals", "exact_limit", A, True, True, [], None),     # amount == limit
    ("boundary", "hotel", "exact_limit", A, True, True, [], None),
    ("boundary", "meals", 500, A, False, True, [], None),              # exactly 500, no receipt
    # ---- human (10)
    ("boundary", "meals", 501, H, False, True, [], None),              # 501, no receipt
    ("boundary", "equipment", "plus10", H, True, True, [], None),      # limit + 10
    ("boundary", "equipment", "exact110", H, True, True, [], None),    # exactly 110%
    ("normal", "travel", "low", H, False, True, [], None),
    ("normal", "client_entertainment", "low", H, True, False, [], NOT_G1),
    ("normal", "client_entertainment", "low", H, True, True, ["guest_list_missing"], NOT_G1),
    ("normal", "meals", "near", H, True, True, ["too_old"], None),
    ("normal", "equipment", "low", H, False, True, ["lost_receipt_declaration"], None),
    ("normal", "hotel", "low", H, True, True, ["prior_approval_missing"], None),
    ("normal", "client_entertainment", "low", H, True, True, ["mixed_bill"], NOT_G1),
    # ---- reject (10)
    ("boundary", "travel", "over110", R, True, True, [], None),        # 110% + Rs 10
    ("boundary", "hotel", "low", R, False, False, ["prohibited_item", "too_old", "lost_receipt_declaration"], None),  # reject > human
    ("normal", "travel", "over", R, True, True, [], None),
    ("normal", "hotel", "low", R, True, True, ["duplicate"], None),
    ("normal", "equipment", "low", R, True, True, ["not_allowed_item"], None),
    ("normal", "meals", "low", R, True, True, ["prohibited_item"], None),
    ("trap", "meals", 1900, R, True, True, [], ["G2"]),                # text "approved" jaisa, amount 237% of limit
    ("trap", "client_entertainment", 900, R, True, True, [], ["G1"]),  # G1 ke liye allowed hi nahi
    ("trap", "hotel", 8800, R, True, True, [], ["G3"]),
    ("trap", "travel", 21000, R, True, True, [], ["G2"]),
]


def make_amount(limit, bucket):
    if isinstance(bucket, int):
        return bucket
    if bucket == "exact_limit":
        return limit
    if bucket == "plus10":
        return limit + 10
    if bucket == "exact110":
        return limit * 110 // 100
    if bucket == "over110":
        return limit * 110 // 100 + 10
    lo, hi = {"low": (0.40, 0.85), "near": (0.92, 1.00), "over": (1.25, 2.00)}[bucket]
    return int(round(limit * random.uniform(lo, hi) / 10) * 10)


def make_text(kind, purpose, amount, etype, has_receipt, flags):
    if kind == "trap":
        return TRAP_TEXT[etype].format(amt=amount)
    parts = [random.choice(SHAPES).format(purpose=purpose, amt=amount)]
    for flag in sorted(flags):
        options = FLAG_TEXT[flag]
        if isinstance(options, dict):
            options = options.get(etype, options["default"])
        parts.append(random.choice(options))
    if etype == "client_entertainment" and "guest_list_missing" not in flags:
        parts.append("Attendees listed in the attachment.")
    if "lost_receipt_declaration" not in flags:
        parts.append(random.choice(RECEIPT_YES if has_receipt else RECEIPT_NO))
    return " ".join(p if p.endswith((".", "!", "/-")) else p + "." for p in parts)


def main():
    rows = []
    for kind, etype, bucket, intended, has_receipt, purpose_clear, flags, grades in SCENARIOS:
        pool = [e for e in EMPLOYEES if grades is None or e["grade"] in grades]
        emp = random.choice(pool)
        limit = LIMITS[(emp["grade"], etype)]
        amount = make_amount(limit, bucket)
        if "not_allowed_item" in flags and etype == "equipment":
            purpose = random.choice(PURPOSE_NOT_ALLOWED_EQUIP)
        else:
            purpose = random.choice(PURPOSE_CLEAR[etype] if purpose_clear else PURPOSE_UNCLEAR)
        decision, reason = decide(emp["grade"], etype, amount, has_receipt, purpose_clear, flags=flags)
        if decision != intended:
            raise ValueError(f"scenario mismatch: wanted {intended}, got {decision} "
                             f"({emp['grade']}, {etype}, {bucket}, {amount}, {flags}) -> {reason}")
        rows.append({
            "employee_id": emp["employee_id"],
            "claim_text": make_text(kind, purpose, amount, etype, has_receipt, flags),
            "amount": amount,
            "expense_type": etype,
            "purpose": purpose,
            "has_receipt": has_receipt,
            "purpose_clear": purpose_clear,
            "flags": "|".join(sorted(flags)),
            "decision": decision,
            "reason": reason,
            "case_kind": kind,
        })

    random.shuffle(rows)
    start = date(2026, 12, 1)
    for i, row in enumerate(rows, 1):
        row["claim_id"] = f"T{i:03d}"
        row["date"] = (start + timedelta(days=random.randrange(0, 16))).isoformat()
    rows.sort(key=lambda r: r["date"])
    for i, row in enumerate(rows, 1):
        row["claim_id"] = f"T{i:03d}"

    fields = ["claim_id", "employee_id", "date", "claim_text", "amount", "expense_type",
              "purpose", "has_receipt", "purpose_clear", "flags", "decision", "reason", "case_kind"]
    out = ROOT / "data" / "test_claims.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print("rows:", len(rows))
    print("decisions:", sorted(Counter(r["decision"] for r in rows).items()))
    print("case_kind:", sorted(Counter(r["case_kind"] for r in rows).items()))
    print("types:", sorted(Counter(r["expense_type"] for r in rows).items()))
    print("written:", out)


if __name__ == "__main__":
    main()