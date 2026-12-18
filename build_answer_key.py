"""Answer key for Chroma experiment 1: har human past-claim ke liye 'sahi policy pages'.

Key experiments chalne SE PEHLE fix hoti hai. Result dekh kar badalna = cheating.
Sirf past (dev) claims. Test claims ko haath nahi lagate.
"""
import csv
from collections import Counter

from src.chunking import load_policy_chunks
from src.rules import DATA_DIR

# type -> us type ki policy ka "Going over the limit" page
OVER_LIMIT = {
    "meals": "01_meals::5",
    "travel": "02_travel::6",
    "hotel": "03_hotel::5",
    "equipment": "04_equipment::8",
    "client_entertainment": "05_client_entertainment::6",
}
# type -> us type ki policy ka "Receipts and purpose" page
RECEIPTS = {
    "meals": "01_meals::4",
    "travel": "02_travel::5",
    "hotel": "03_hotel::4",
    "equipment": "04_equipment::5",
    "client_entertainment": "05_client_entertainment::5",
}

# 'prior approval' wala page: travel mein business class, hotel mein long stay (policy text padh kar confirm kiya)
APPROVAL_PAGE = {"travel": "02_travel::4", "hotel": "03_hotel::6"}

# reason ka tukda (substring) -> sahi pages (type par depend karne wale function se)
RULES = [
    ("slightly over limit", lambda t: [OVER_LIMIT[t], "08_exceptions_and_escalation::6"]),
    ("receipt missing", lambda t: [RECEIPTS[t], "06_receipts_and_approvals::2"]),
    ("purpose unclear", lambda t: [RECEIPTS[t]]),
    ("receipt lost", lambda t: ["06_receipts_and_approvals::4"]),
    ("older than 30 days", lambda t: ["06_receipts_and_approvals::5"]),
    ("guest list missing", lambda t: ["05_client_entertainment::4"]),
    ("mixed bill", lambda t: ["07_prohibited_expenses::3"]),
    ("multiple items without separate prices", lambda t: ["04_equipment::6"]),
    ("prior approval needed", lambda t: [APPROVAL_PAGE[t]]),
]


def right_pages(expense_type, reason):
    parts = [p.strip() for p in reason.split(";")]
    if any(p.startswith("receipt lost") for p in parts):
        parts = [p for p in parts if p != "receipt missing"]    # lost receipt ka natija hai, alag reason nahi
    pages, unmapped = [], []
    for part in parts:
        for needle, fn in RULES:
            if needle in part:
                pages += fn(expense_type)
                break
        else:
            unmapped.append(part)
    if unmapped:
        raise ValueError(f"reason not in key rules: {unmapped}")      # chupke se skip nahi
    return list(dict.fromkeys(pages))                               # duplicates hatao, order rakho


chunks = load_policy_chunks()
ids = {c["id"] for c in chunks}

with open(DATA_DIR / "past_claims.csv", newline="", encoding="utf-8") as f:
    human = [r for r in csv.DictReader(f) if r["decision"] == "human"]

key = []
for r in human:
    pages = right_pages(r["expense_type"], r["reason"])
    missing = [p for p in pages if p not in ids]
    if missing:
        raise ValueError(f"{r['claim_id']}: page ids not in cabinet: {missing}")
    key.append({"claim_id": r["claim_id"], "expense_type": r["expense_type"],
                "reason": r["reason"], "right_pages": "|".join(pages)})

out = DATA_DIR / "policy_answer_key.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["claim_id", "expense_type", "reason", "right_pages"])
    w.writeheader()
    w.writerows(key)

print(f"human past claims: {len(human)}   rows in key: {len(key)}   every page id exists in the cabinet: yes")
print(f"written: {out}")
print("\nclaims per right page (ek claim ke 1-2 pages ho sakte hain):")
for page, n in Counter(p for k in key for p in k["right_pages"].split("|")).most_common():
    print(f"  {n:2d} | {page}")

print("\n'prior approval' claims and their pages:")
for k in key:
    if "prior approval needed" in k["reason"]:
        print(" ", k["claim_id"], k["expense_type"], "->", k["right_pages"])