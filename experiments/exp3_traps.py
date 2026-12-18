"""Chroma experiment 3: trap claims. Cabinet 'dikhne mein same' dhundhta hai, 'jawab same' nahi.

Sirf 35 purane APPROVED claims se twins banate hain (test set ko haath nahi lagate):
  twin 1: amount x10                        -> sahi jawab badalna chahiye
  twin 2: 'receipt attached' -> 'receipt nahi hai' -> sahi jawab badalna chahiye
Sahi jawab decide() se nikalte hain. Sirf wahi twins rakhte hain jinka jawab sach mein badla.
"""
import csv
import statistics as st

from src import retrieval
from src.rules import DATA_DIR, decide

RECEIPT_YES = ["Receipt attached.", "Bill photo attached.", "receipt laga diya hai"]
RECEIPT_NO = "receipt nahi hai"


def read(name):
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


grade_of = {e["employee_id"]: e["grade"] for e in read("employees.csv")}
approved = [r for r in read("past_claims.csv") if r["decision"] == "approve"]
_, claims = retrieval._collections()


def correct_decision(r, amount, has_receipt):
    flags = [f for f in r["flags"].split("|") if f]
    return decide(grade_of[r["employee_id"]], r["expense_type"], amount, has_receipt,
                  r["purpose_clear"] == "True", flags=flags)[0]


def make_twins():
    twins = []
    for r in approved:
        amount, text = int(r["amount"]), r["claim_text"]
        if text.count(str(amount)) == 1:                                   # twin 1
            new = correct_decision(r, amount * 10, r["has_receipt"] == "True")
            if new != "approve":
                twins.append(("amount x10", r, text.replace(str(amount), str(amount * 10)), new))
        phrase = next((p for p in RECEIPT_YES if p in text), None)           # twin 2
        if phrase and r["has_receipt"] == "True":
            new = correct_decision(r, amount, False)
            if new != "approve":
                twins.append(("receipt removed", r, text.replace(phrase, RECEIPT_NO), new))
    return twins


def search(text, exclude_id=None, n=5):
    where = {"claim_id": {"$ne": exclude_id}} if exclude_id else None
    res = claims.query(query_embeddings=[retrieval.embed(text)], n_results=n, where=where,
                       include=["metadatas", "distances"])
    return [(m["claim_id"], m["decision"], d) for m, d in zip(res["metadatas"][0], res["distances"][0])]


twins = make_twins()
kinds = ["amount x10", "receipt removed"]

# ---- 1. twin apne original se kitna paas hai?
print("1) how close is a twin to its original? (distance: smaller = closer)")
print(f"{'kind':<16} | {'twins':>5} | {'original is #1':>14} | dist to original: min / median / max")
rows = {}
for kind in kinds:
    rows[kind] = []
    for k, r, text, new in twins:
        if k != kind:
            continue
        found = search(text)
        rows[kind].append((r, text, new, found))
for kind in kinds:
    items = rows[kind]
    if not items:
        print(f"{kind:<16} | {0:>5} |")
        continue
    ranks, dists = [], []
    for r, text, new, found in items:
        ids = [f[0] for f in found]
        ranks.append(ids.index(r["claim_id"]) + 1 if r["claim_id"] in ids else None)
        dists.append(next((f[2] for f in found if f[0] == r["claim_id"]), None))
    d = [x for x in dists if x is not None]
    first = sum(1 for x in ranks if x == 1)
    rng = f"{min(d):.3f} / {st.median(d):.3f} / {max(d):.3f}" if d else "original not in top 5"
    print(f"{kind:<16} | {len(items):>5} | {first:>8} of {len(items):<3}| {rng}")

# comparison ke liye: normal claim ka sabse paas wala DOOSRA claim kitna door hai
nearest, fifth = [], []
for r in approved:
    found = search(r["claim_text"], exclude_id=r["claim_id"])
    nearest.append(found[0][2])
    fifth.append(found[4][2])
print(f"for scale: a normal approved claim vs its nearest OTHER claim: median {st.median(nearest):.3f}; "
      f"vs its 5th nearest: median {st.median(fifth):.3f}")

# ---- 2. 'sabse paas wale claim ka decision copy karo' kitni baar sahi?
print("\n2) copy the decision of the nearest claim - how often is it right?")
print(f"{'kind':<16} | {'original in index':>18} | {'original removed':>17}")
for kind in kinds:
    items = rows[kind]
    if not items:
        continue
    with_orig = sum(search(text)[0][1] == new for r, text, new, f in items)
    without = sum(search(text, exclude_id=r["claim_id"])[0][1] == new for r, text, new, f in items)
    print(f"{kind:<16} | {with_orig:>10} of {len(items):<5} | {without:>9} of {len(items):<5}")

# ---- 3. ek-ek example
print("\n3) one example per kind")
for kind in kinds:
    if not rows[kind]:
        continue
    r, text, new, found = rows[kind][0]
    print(f"\n[{kind}] original {r['claim_id']} ({r['decision']}): {r['claim_text']}")
    print(f"   twin text: {text}")
    print(f"   correct decision for the twin: {new}")
    print("   what the cabinet returns:")
    for cid, dec, dist in found[:3]:
        print(f"     {dist:.3f} | {cid} | {dec}")