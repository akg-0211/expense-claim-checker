import csv
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent 
LEAK_THRESHOLD = 0.5      # Jaccard similarity isse upar = shak (normal/boundary rows ke liye)


def load(name):
    with open(ROOT / "data" / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def tokens(text):
    # numbers hata do: hum shabdon ki similarity naap rahe hain, amount ki nahi
    return {t for t in re.findall(r"[a-z]+", text.lower())}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


past = load("past_claims.csv")
test = load("test_claims.csv")
past_tok = [(p, tokens(p["claim_text"])) for p in past]

# 1) (employee, type, amount) combo past mein to nahi hai?
past_keys = {(p["employee_id"], p["expense_type"], p["amount"]) for p in past}
dups = [t["claim_id"] for t in test if (t["employee_id"], t["expense_type"], t["amount"]) in past_keys]
print("exact (employee, type, amount) copies:", dups)

# 2) har test claim ka sabse milta-julta past claim
by_kind = defaultdict(list)
leaks = []
for t in test:
    tt = tokens(t["claim_text"])
    best_p, best_s = max(((p, jaccard(tt, pt)) for p, pt in past_tok), key=lambda x: x[1])
    by_kind[t["case_kind"]].append(best_s)
    if t["case_kind"] != "trap" and best_s >= LEAK_THRESHOLD:
        leaks.append((t["claim_id"], round(best_s, 2), best_p["claim_id"]))
    if t["case_kind"] == "trap":
        print(f"TRAP {t['claim_id']} (truth: {t['decision']}) -> nearest past {best_p['claim_id']} "
              f"sim={best_s:.2f} (past decision: {best_p['decision']}) | {t['claim_text']}")

print()
for kind, sims in sorted(by_kind.items()):
    print(f"{kind:9} n={len(sims):2}  max sim={max(sims):.2f}  mean sim={sum(sims)/len(sims):.2f}")
print(f"possible leaks (non-trap, sim >= {LEAK_THRESHOLD}):", leaks)