import csv

from src.extract import flag_conflicts
from src.rules import DATA_DIR

bad = []
total = 0
for name in ("past_claims.csv", "test_claims.csv"):
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            total += 1
            flags = [x for x in row["flags"].split("|") if x]
            conflicts = flag_conflicts(row["expense_type"], flags)
            if conflicts:
                bad.append((row["claim_id"], row["expense_type"], conflicts))

print("truth rows checked:", total)
print("rows where guard table disagrees with truth:", bad)