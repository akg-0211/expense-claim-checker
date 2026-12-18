from collections import Counter

from src import graph
from src.graph import build_graph, extract_oracle, ORACLE

EXPECTED_AUTO, EXPECTED_HUMAN = 85, 45        # run_b1.py ka purana nateeja

PAST_IDS = {r["claim_id"] for r in graph._read("past_claims.csv")}

calls = {"n": 0}


def counting_retrieve(state):
    calls["n"] += 1
    return graph.retrieve(state)


app = build_graph(extract_node=extract_oracle, retrieve_node=counting_retrieve)

matches, mismatches, routing = 0, [], Counter()
human_outs = []
for row in ORACLE.values():
    out = app.invoke({"claim_id": row["claim_id"], "employee_id": row["employee_id"],
                      "claim_text": row["claim_text"]})
    is_human = out["final_note"].startswith("sent to human")
    routing["human_review" if is_human else "finalize"] += 1
    if out["decision"] == row["decision"]:
        matches += 1
    else:
        mismatches.append((row["claim_id"], row["decision"], out["decision"]))
    if is_human:
        human_outs.append(out)

n_human = routing["human_review"]
print("---- Check 1: verdicts unchanged (retrieve ne kuch bigada nahi)")
print(f"graph decision == CSV decision: {matches}/{len(ORACLE)}   mismatches: {mismatches}")
print(f"routing: {dict(routing)}   (run_b1 mein tha: finalize {EXPECTED_AUTO}, human_review {EXPECTED_HUMAN})")

print("\n---- Check 2: retrieve sirf human claims ke liye bula")
print(f"retrieve calls: {calls['n']}   human claims: {n_human}   -> {'OK' if calls['n'] == n_human else 'PROBLEM'}")

print("\n---- Check 3: har human claim ka folder sach mein bhara hai?")
failed = [o["claim_id"] for o in human_outs if o.get("retrieval_note")]
full = [o for o in human_outs if len(o.get("policy_chunks", [])) == 3 and len(o.get("similar_claims", [])) == 3]
leaks = [o["claim_id"] for o in human_outs
         if o["claim_id"] in {s["claim_id"] for s in o.get("similar_claims", [])}]
print(f"retrieval failed (note set): {len(failed)}   {failed[:3]}")
if failed:
    print("  first error:", next(o["retrieval_note"] for o in human_outs if o.get("retrieval_note")))
print(f"folders with 3 policy + 3 similar: {len(full)} of {n_human}")
print(f"own claim inside its own similar list: {len(leaks)}   {leaks}")

print("\n---- Check 4: experiment 1b jaisa hi score aana chahiye (tumhare run mein 33 of 35)")
key = {k["claim_id"]: set(k["right_pages"].split("|")) for k in graph._read("policy_answer_key.csv")}
past_h = [o for o in human_outs if o["claim_id"] in key]
hits = sum(bool({p["id"] for p in o["policy_chunks"]} & key[o["claim_id"]]) for o in past_h)
print(f"right policy page in top 3: {hits} of {len(past_h)}")

# ---- 3 reviewer packets, sirf PURANE claims se (test claims nahi dekhte)
print("\n---- 3 reviewer packets (sirf past claims)")
seen_reasons, shown = set(), 0
for o in human_outs:
    if o["claim_id"] not in PAST_IDS or o["reason"] in seen_reasons or not o.get("similar_claims"):
        continue
    seen_reasons.add(o["reason"])
    shown += 1
    print("=" * 72)
    print(f"{o['claim_id']} | grade {o['grade']} | {o['claim_text'][:90]}")
    print(f"rules said: human | {o['reason']}")
    print(f"policy question: {o.get('policy_question')}")
    print("policy sections to read:")
    for p in o["policy_chunks"]:
        print(f"   {p['dist']:.3f} | {p['policy']} -> {p['section']}")
    print("similar past claims:")
    for s in o["similar_claims"]:
        print(f"   {s['dist']:.3f} | {s['claim_id']} | {s['grade']} | {s['expense_type']} | "
              f"{s['amount']} | {s['decision']} | {s['reason']}")
    if shown == 3:
        break