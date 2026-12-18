import csv
from collections import Counter
from src.rules import LIMITS

with open("data/employees.csv", newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

print("rows:", len(rows))
print("unique ids:", len({r["employee_id"] for r in rows}))
print("grades:", sorted(Counter(r["grade"] for r in rows).items()))
print("depts:", sorted(Counter(r["department"] for r in rows).items()))

valid_grades = {g for g, _ in LIMITS}
print("bad grades:", [r["employee_id"] for r in rows if r["grade"] not in valid_grades])