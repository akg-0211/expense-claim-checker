import csv
import random
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from src.rules import decide, LIMITS

SEED = 42
ROOT = Path(__file__).resolve().parent.parent
random.seed(SEED)

with open(ROOT / "data" / "employees.csv", newline="", encoding="utf-8") as f:
    EMPLOYEES = list(csv.DictReader(f))

# ---------------------------------------------------------------- text pieces
PURPOSE_CLEAR = {
    "meals": [
        "Lunch with my own team during release night",
        "Dinner while travelling for audit",
        "Team lunch after sprint release",
        "Working lunch with my own team at the office during audit prep",
        "lunch during internal training in Pune",
    ],
    "travel": [
        "Flight Delhi to Mumbai for client meeting",
        "Train tickets to Pune for project kickoff",
        "Cab and flight to Bengaluru for training",
        "Bus and auto to vendor site in Hosur",
        "Flite Hyderabad to Chennai for review meeting",
    ],
    "hotel": [
        "Hotel stay in Pune for client workshop",
        "1 night hotel in Chennai during site audit",
        "hotel in Jaipur for vendor meeting",
        "Hotel Kolkata, audit visit",
    ],
    "equipment": [
        "Monitor for home-office setup",
        "Ergonomic chair for desk job",
        "External keyboard and mouse for office",
        "Headset for client calls",
        "USB hub for the team room",
    ],
    "client_entertainment": [
        "Dinner with ClientCo procurement team",
        "Lunch with prospect from Acme Textiles",
        "Coffee and snacks for client workshop",
        "client ka dinner, project renewal discussion",
    ],
}
PURPOSE_NOT_ALLOWED_EQUIP = ["Replacement company laptop", "New phone for work", "Tablet for field visits"]
PURPOSE_UNCLEAR = ["misc expense", "as discussed", "work related", "office stuff", "per manager", "other"]

BASE = [
    "{purpose}. Total Rs {amt}.",
    "{purpose} - amt {amt}",
    "{purpose}, paid {amt} rs from my pocket",
    "{purpose} ka kharcha {amt} rupay hua",
    "{purpose} expnse rs.{amt}",
]

FLAG_TEXT = {
    "guest_list_missing": ["No guest names noted.", "guests ka naam yaad nahi"],
    "mixed_bill": ["Bill has food and drinks together.", "bill mei khana aur drinks dono hai"],
    "too_old": ["Submitting late, expense was 45 days ago.", "bahut der se submit kar raha, 2 mahine purana hai"],
    "lost_receipt_declaration": ["Receipt lost, declaration attached.", "receipt kho gayi, declaration laga raha hu"],
    "prior_approval_missing": {
        "travel": ["Flew business class.", "International trip to Singapore."],
        "hotel": ["Stayed 9 nights."],
        "default": ["Needs prior approval, not taken."],
    },
    "items_without_prices": ["Bought monitor, mouse and cable, one total only."],
    "prohibited_item": ["Bill includes alcohol.", "includes cigarettes", "also bought personal gift items"],
    "not_allowed_item": {
        "hotel": ["Includes minibar and spa charges.", "Stayed with my relatives, claiming nightly rate."],
        "equipment": ["Bought it myself, IT queue was long.", "IT ne kaha khud claim kar lo"],
        "default": ["Item not covered by policy."],
    },
    "duplicate": ["Same bill as the claim I sent last week.", "dobara submit kar raha, pehle bhi bheja tha"],
}
RECEIPT_YES = ["Receipt attached.", "Bill photo attached.", "receipt laga diya hai"]
RECEIPT_NO = ["No receipt.", "receipt nahi hai"]

# --------------------------------------------------------------- scenarios
# (count, type, bucket, intended, has_receipt, purpose_clear, flags, allowed_grades)
A, H, R = "approve", "human", "reject"
NOT_G1 = ["G2", "G3", "G4", "G5"]
SCENARIOS = [
    # ---- approve (35)
    (6, "meals", "low", A, True, True, [], None),
    (3, "meals", "near", A, True, True, [], None),
    (5, "travel", "low", A, True, True, [], None),
    (2, "travel", "near", A, True, True, [], None),
    (4, "hotel", "low", A, True, True, [], None),
    (2, "hotel", "near", A, True, True, [], None),
    (4, "equipment", "low", A, True, True, [], None),
    (5, "client_entertainment", "low", A, True, True, [], NOT_G1),
    (4, "meals", "tiny", A, False, True, [], None),          # <= 500, receipt not needed
    # ---- human (35)
    (1, "meals", "exact110", H, True, True, [], None),         # boundary: exactly 110%
    (1, "travel", "exact110", H, True, True, [], None),
    (1, "hotel", "exact110", H, True, True, [], None),
    (1, "client_entertainment", "exact110", H, True, True, [], NOT_G1),
    (2, "meals", "just_over", H, True, True, [], None),
    (2, "travel", "just_over", H, True, True, [], None),
    (2, "hotel", "just_over", H, True, True, [], None),
    (1, "equipment", "just_over", H, True, True, [], None),
    (1, "client_entertainment", "just_over", H, True, True, [], NOT_G1),
    (2, "hotel", "low", H, False, True, [], None),             # receipt missing
    (1, "travel", "low", H, False, True, [], None),
    (1, "equipment", "low", H, False, True, [], None),
    (1, "meals", "near", H, False, True, [], None),
    (1, "hotel", "low", H, False, True, ["lost_receipt_declaration"], None),
    (1, "meals", "near", H, False, True, ["lost_receipt_declaration"], None),
    (1, "meals", "low", H, True, False, [], None),             # purpose unclear
    (1, "travel", "low", H, True, False, [], None),
    (1, "equipment", "low", H, True, False, [], None),
    (2, "client_entertainment", "low", H, True, True, ["guest_list_missing"], NOT_G1),
    (1, "client_entertainment", "low", H, True, True, ["mixed_bill"], NOT_G1),
    (1, "hotel", "low", H, True, True, ["too_old"], None),
    (1, "travel", "low", H, True, True, ["too_old"], None),
    (2, "travel", "low", H, True, True, ["prior_approval_missing"], None),
    (1, "hotel", "low", H, True, True, ["prior_approval_missing"], None),
    (1, "equipment", "low", H, True, True, ["items_without_prices"], None),
    (1, "hotel", "just_over", H, True, False, [], None),       # combos: two reasons together
    (1, "travel", "low", H, False, True, ["too_old"], None),
    (1, "meals", "near", H, False, False, [], None),
    (1, "equipment", "just_over", H, True, True, ["items_without_prices"], None),
    # ---- reject (30)
    (3, "meals", "over", R, True, True, [], None),
    (3, "travel", "over", R, True, True, [], None),
    (3, "hotel", "over", R, True, True, [], None),
    (2, "equipment", "over", R, True, True, [], None),
    (2, "client_entertainment", "over", R, True, True, [], NOT_G1),
    (3, "client_entertainment", "low", R, True, True, [], ["G1"]),   # not allowed for G1
    (3, "meals", "low", R, True, True, ["prohibited_item"], None),
    (2, "client_entertainment", "low", R, True, True, ["prohibited_item"], NOT_G1),
    (3, "hotel", "low", R, True, True, ["not_allowed_item"], None),
    (2, "equipment", "low", R, True, True, ["not_allowed_item"], None),
    (1, "meals", "low", R, True, True, ["duplicate"], None),
    (1, "travel", "low", R, True, True, ["duplicate"], None),
    (1, "hotel", "low", R, True, True, ["duplicate"], None),
    (1, "equipment", "low", R, True, True, ["duplicate"], None),
]


def make_amount(limit, bucket):
    if limit == 0:                       # type not allowed for this grade: any amount
        return random.randrange(500, 1500, 10)
    if bucket == "tiny":
        return random.randrange(150, 501, 10)
    if bucket == "exact110":
        return limit * 110 // 100        # limits are multiples of 100 -> exact integer
    lo, hi = {"low": (0.40, 0.85), "near": (0.92, 1.00),
              "just_over": (1.02, 1.09), "over": (1.25, 2.00)}[bucket]
    amt = round(limit * random.uniform(lo, hi) / 10) * 10
    if bucket == "just_over":
        amt = min(max(amt, limit + 10), limit * 110 // 100)
    return int(amt)


def make_text(purpose, amount, etype, has_receipt, flags):
    parts = [random.choice(BASE).format(purpose=purpose, amt=amount)]
    for flag in sorted(flags):
        options = FLAG_TEXT[flag]
        if isinstance(options, dict):
            options = options.get(etype, options["default"])
        parts.append(random.choice(options))
    if etype == "client_entertainment" and "guest_list_missing" not in flags:
        parts.append("Guest list attached.")
    if "lost_receipt_declaration" not in flags:
        parts.append(random.choice(RECEIPT_YES if has_receipt else RECEIPT_NO))
    return ". ".join(p.rstrip(".") for p in parts) + "."


def main():
    rows = []
    for count, etype, bucket, intended, has_receipt, purpose_clear, flags, grades in SCENARIOS:
        pool = [e for e in EMPLOYEES if grades is None or e["grade"] in grades]
        for _ in range(count):
            emp = random.choice(pool)
            limit = LIMITS[(emp["grade"], etype)]
            amount = make_amount(limit, bucket)
            if "not_allowed_item" in flags and etype == "equipment":
                purpose = random.choice(PURPOSE_NOT_ALLOWED_EQUIP)
            else:
                purpose = random.choice(PURPOSE_CLEAR[etype] if purpose_clear else PURPOSE_UNCLEAR)
            decision, reason = decide(emp["grade"], etype, amount, has_receipt, purpose_clear, flags=flags)
            if decision != intended:     # scenario ka irada vs rule engine ka faisla
                raise ValueError(f"scenario mismatch: wanted {intended}, got {decision} "
                                 f"({emp['grade']}, {etype}, {bucket}, {amount}, {flags}) -> {reason}")
            rows.append({
                "employee_id": emp["employee_id"],
                "claim_text": make_text(purpose, amount, etype, has_receipt, flags),
                "amount": amount,
                "expense_type": etype,
                "purpose": purpose,
                "has_receipt": has_receipt,
                "purpose_clear": purpose_clear,
                "flags": "|".join(sorted(flags)),
                "decision": decision,
                "reason": reason,
                "_exact110": bucket == "exact110",
            })

    random.shuffle(rows)
    start = date(2026, 6, 1)
    for i, row in enumerate(rows, 1):
        row["claim_id"] = f"C{i:03d}"
        row["date"] = (start + timedelta(days=random.randrange(0, 192))).isoformat()
    rows.sort(key=lambda r: r["date"])
    for i, row in enumerate(rows, 1):
        row["claim_id"] = f"C{i:03d}"

    fields = ["claim_id", "employee_id", "date", "claim_text", "amount", "expense_type",
              "purpose", "has_receipt", "purpose_clear", "flags", "decision", "reason"]
    out = ROOT / "data" / "past_claims.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print("rows:", len(rows))
    print("decisions:", sorted(Counter(r["decision"] for r in rows).items()))
    print("types:", sorted(Counter(r["expense_type"] for r in rows).items()))
    print("exactly-110% rows:", sum(r["_exact110"] for r in rows))
    print("rows with flags:", sum(1 for r in rows if r["flags"]))
    print("written:", out)


if __name__ == "__main__":
    main()