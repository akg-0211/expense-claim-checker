"""Chroma experiment 1: policy cabinet se sahi page nikalne ke liye kaise poochein?

A = claim text akela
B = claim text + rules ka reason
C = B + metadata filter (claim ki apni policy + 3 shared policies)

Score: top 3 mein koi bhi 'sahi page' (data/policy_answer_key.csv) aaya to hit.
Sirf 35 dev human claims. Key pehle se locked hai.
"""
import csv
import re

from src import retrieval
from src.rules import DATA_DIR

K = 3
TYPE_PREFIX = {
    "meals": "01_meals",
    "travel": "02_travel",
    "hotel": "03_hotel",
    "equipment": "04_equipment",
    "client_entertainment": "05_client_entertainment",
}
SHARED = ["06_receipts_and_approvals", "07_prohibited_expenses", "08_exceptions_and_escalation"]


def read(name):
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


claims = {r["claim_id"]: r for r in read("past_claims.csv")}
key = read("policy_answer_key.csv")

policies, _ = retrieval._collections()
meta = policies.get(include=["metadatas"])
file_of = {i: m["file"] for i, m in zip(meta["ids"], meta["metadatas"])}      # chunk id -> file ka naam


def files_for(expense_type):
    prefixes = [TYPE_PREFIX[expense_type]] + SHARED
    return sorted({f for i, f in file_of.items() if i.split("::")[0] in prefixes})


def ask(text, where=None):
    res = policies.query(query_embeddings=[retrieval.embed(text)], n_results=K,
                         where=where, include=["distances"])
    return res["ids"][0]


def way_a(c):
    return ask(c["claim_text"])


def way_b(c):
    return ask(f'{c["claim_text"]} {c["reason"]}')


def way_c(c):
    return ask(f'{c["claim_text"]} {c["reason"]}',
               where={"file": {"$in": files_for(c["expense_type"])}})


def way_d(c):
    # sirf type + reason, numbers hata kar. Claim text bhi nahi.
    reason = re.sub(r"\d{3,}", "", c["reason"])
    reason = re.sub(r"\s+", " ", reason).strip()
    return ask(f'{c["expense_type"].replace("_", " ")} claim, {reason}')


WAYS = {"A claim text only": way_a, "B + rule reason": way_b, "C B + filter": way_c,"D type+reason only": way_d}

def group(reason):
    if "receipt lost" in reason:
        return "other"
    if "over limit" in reason:
        return "over limit"
    if "receipt missing" in reason or "purpose unclear" in reason:
        return "receipt/purpose"
    return "other"


GROUPS = ["over limit", "receipt/purpose", "other"]
size = {g: sum(group(k["reason"]) == g for k in key) for g in GROUPS}

results = {w: {} for w in WAYS}          # way -> claim_id -> top3 ids
for k in key:
    c = claims[k["claim_id"]]
    for w, fn in WAYS.items():
        results[w][k["claim_id"]] = fn(c)


def hit(k, w):
    return bool(set(results[w][k["claim_id"]]) & set(k["right_pages"].split("|")))


print(f"hit = at least one right page inside the top {K}\n")
print(f"{'way':<20} | {'all ' + str(len(key)):>7} | " +
      " | ".join(f"{g} ({size[g]})" for g in GROUPS))
for w in WAYS:
    row = [sum(hit(k, w) for k in key)]
    row += [sum(hit(k, w) for k in key if group(k["reason"]) == g) for g in GROUPS]
    print(f"{w:<20} | {row[0]:>7} | " + " | ".join(f"{n:>{len(g) + 4}}" for n, g in zip(row[1:], GROUPS)))

print("\nmissed claims:")
for w in WAYS:
    print(f"  {w}: {[k['claim_id'] for k in key if not hit(k, w)]}")

print("\nexamples (OK = a right page, -- = not a right page):")
for cid in ["C017", "C021", "C014"]:
    k = next(x for x in key if x["claim_id"] == cid)
    right = set(k["right_pages"].split("|"))
    print(f"\n{cid} | {k['reason']} | right pages: {sorted(right)}")
    for w in WAYS:
        tops = [f"{'OK' if i in right else '--'} {i}" for i in results[w][cid]]
        print(f"   {w:<20} {tops}")