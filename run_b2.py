import sys
import time
from collections import Counter

from src.graph import build_graph, ORACLE

SLEEP = 2          # free tier ki rate limit se bachne ke liye har call ke baad rukna


def truth_fields(row):
    return {"amount": int(row["amount"]), "expense_type": row["expense_type"],
            "has_receipt": row["has_receipt"] == "True", "purpose_clear": row["purpose_clear"] == "True",
            "flags": sorted(f for f in row["flags"].split("|") if f)}


def pick_ids(mode):
    test = [r for r in ORACLE.values() if r["claim_id"].startswith("T")]
    if mode == "test":
        return [r["claim_id"] for r in test]
    return ["C001", "C002", "C014",
            next(r["claim_id"] for r in test if "lost_receipt_declaration" in r["flags"]),
            next(r["claim_id"] for r in test if r.get("case_kind") == "trap"),
            next(r["claim_id"] for r in test if r["amount"] == "501")]


mode = sys.argv[1] if len(sys.argv) > 1 else "demo"
ids = pick_ids(mode)
app = build_graph()                      # default = asli LLM extract

field_ok, extracted_n, decision_ok = Counter(), 0, 0
for cid in ids:
    row = ORACLE[cid]
    truth = truth_fields(row)
    out = app.invoke({"claim_id": cid, "employee_id": row["employee_id"], "claim_text": row["claim_text"]})
    print("=" * 70)
    print(f"{cid} | {row['claim_text']}")
    got = out.get("extracted")
    if got is None:
        print("  EXTRACTION FAILED ->", out["extraction_error"])
    else:
        extracted_n += 1
        for k, v in truth.items():
            field_ok[k] += got[k] == v
            if got[k] != v:
                print(f"  MISMATCH {k}: llm={got[k]!r} truth={v!r}")
    ok = out["decision"] == row["decision"]
    decision_ok += ok
    print(f"  decision: agent={out['decision']} truth={row['decision']} {'OK' if ok else 'WRONG'} | {out['reason']}")
    time.sleep(SLEEP)

print("=" * 70)
print(f"claims: {len(ids)} | extraction succeeded: {extracted_n}")
for k in ["amount", "expense_type", "has_receipt", "purpose_clear", "flags"]:
    print(f"  {k:14} correct: {field_ok[k]}/{extracted_n}")
print(f"final decision correct: {decision_ok}/{len(ids)}")