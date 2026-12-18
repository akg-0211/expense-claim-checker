from collections import Counter

from src.graph import build_graph, extract_oracle, ORACLE


app = build_graph(extract_node=extract_oracle)

def start_state(row):
    return {"claim_id": row["claim_id"], "employee_id": row["employee_id"], "claim_text": row["claim_text"]}


# ---- Part 1: 3 claims, har node ke baad kya badla
shown = set()
for row in ORACLE.values():
    if row["decision"] in shown:
        continue
    shown.add(row["decision"])
    print("=" * 70)
    print(f"{row['claim_id']} (truth: {row['decision']}) | {row['claim_text']}")
    for step in app.stream(start_state(row), stream_mode="updates"):
        for node, update in step.items():
            print(f"  [{node}] -> {update}")
    if len(shown) == 3:
        break

# ---- Part 2: saare 130 claims graph se guzaaro, CSV ke label se milao
print("=" * 70)
matches, mismatches, paths = 0, [], Counter()
for row in ORACLE.values():
    out = app.invoke(start_state(row))
    paths["human_review" if out["final_note"].startswith("sent to human") else "finalize"] += 1
    if out["decision"] == row["decision"]:
        matches += 1
    else:
        mismatches.append((row["claim_id"], row["decision"], out["decision"]))

print(f"graph decision == CSV decision: {matches}/{len(ORACLE)}")
print("mismatches:", mismatches)
print("routing:", dict(paths))