import sys
import time
from collections import Counter, defaultdict

from src.graph import build_graph, ORACLE

SLEEP = 2          # free tier ki rate limit se bachne ke liye har call ke baad rukna
FIELDS = ["amount", "expense_type", "has_receipt", "purpose_clear", "flags"]


def truth_fields(row):
    return {"amount": int(row["amount"]), "expense_type": row["expense_type"],
            "has_receipt": row["has_receipt"] == "True", "purpose_clear": row["purpose_clear"] == "True",
            "flags": sorted(f for f in row["flags"].split("|") if f)}


def error_kind(agent, truth):
    if agent == truth:
        return None
    if agent == "approve":
        return "false approve (unsafe)"
    if agent == "reject":
        return "false reject (employee ka nuksaan)"
    return "extra human review (safe)"


def pick_ids(mode, limit):
    rows = list(ORACLE.values())
    test = [r for r in rows if r["claim_id"].startswith("T")]
    if mode == "test":
        return [r["claim_id"] for r in test]
    if mode == "past":      # dev set: yahan galtiyan dekho, prompt/guard yahin tune karo
        ids = [r["claim_id"] for r in rows if r["claim_id"].startswith("C")]
        return ids[:limit] if limit else ids
    return ["C001", "C002", "C014",
            next(r["claim_id"] for r in test if "lost_receipt_declaration" in r["flags"]),
            next(r["claim_id"] for r in test if r.get("case_kind") == "trap"),
            next(r["claim_id"] for r in test if r["amount"] == "501")]


mode = sys.argv[1] if len(sys.argv) > 1 else "demo"
limit = int(sys.argv[2]) if len(sys.argv) > 2 else None
ids = pick_ids(mode, limit)
app = build_graph()                      # default = asli LLM extract

ok_extracted, extracted_n, decision_ok = Counter(), 0, 0
errors = defaultdict(list)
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
            ok_extracted[k] += got[k] == v
            if got[k] != v:
                print(f"  MISMATCH {k}: llm={got[k]!r} truth={v!r}")
    kind = error_kind(out["decision"], row["decision"])
    decision_ok += kind is None
    if kind:
        errors[kind].append(cid)
    print(f"  decision: agent={out['decision']} truth={row['decision']} {'OK' if kind is None else 'WRONG'} | {out['reason']}")
    time.sleep(SLEEP)

n = len(ids)
print("=" * 70)
print(f"claims: {n} | extraction succeeded: {extracted_n} | failed (sent to human): {n - extracted_n}")
print(f"  {'field':14} {'of extracted':>13} {'of all claims (failed = wrong)':>32}")
for k in FIELDS:
    print(f"  {k:14} {ok_extracted[k]:>6}/{extracted_n:<6} {ok_extracted[k]:>16}/{n}")
print(f"final decision correct: {decision_ok}/{n}")
print("errors by kind:", {k: v for k, v in errors.items()} or "none")