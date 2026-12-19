"""Build a small RDF ontology of the expense domain.

Facts with a fixed shape (grades, limits, flags) live here, so they can be
looked up exactly instead of being remembered by a model.

Output: ontology/expenses.ttl
"""
import csv
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parent.parent
LIMITS_CSV = ROOT / "data" / "limits.csv"
OUT = ROOT / "ontology" / "expenses.ttl"

EX = Namespace("http://example.org/expense#")

# Flags must match src/rules.py. Import them if we can, so the two cannot drift.
try:
    from src.rules import REJECT_FLAGS, HUMAN_FLAGS
    FLAG_SOURCE = "imported from src.rules"
except ImportError:
    REJECT_FLAGS = ["prohibited_item", "not_allowed_item", "duplicate"]
    HUMAN_FLAGS = ["guest_list_missing", "mixed_bill", "too_old",
                   "lost_receipt_declaration", "prior_approval_missing",
                   "items_without_prices"]
    FLAG_SOURCE = "hardcoded fallback (check the names in src/rules.py)"


def read_limits():
    """Return [(grade, expense_type, amount)] from limits.csv, wide or long."""
    with open(LIMITS_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cols = list(rows[0].keys())

    if {"grade", "expense_type"} <= set(cols):
        amount_col = next(c for c in cols if c not in ("grade", "expense_type"))
        return [(r["grade"], r["expense_type"], int(r[amount_col])) for r in rows]

    grade_col = cols[0]
    out = []
    for r in rows:
        for c in cols[1:]:
            out.append((r[grade_col], c, int(r[c])))
    return out


def main():
    g = Graph()
    g.bind("ex", EX)

    for cls in (EX.Grade, EX.ExpenseType, EX.Flag, EX.Decision, EX.Limit):
        g.add((cls, RDF.type, RDFS.Class))

    for name in ("approve", "reject", "human"):
        g.add((EX[name], RDF.type, EX.Decision))

    for flag in REJECT_FLAGS:
        g.add((EX[flag], RDF.type, EX.Flag))
        g.add((EX[flag], EX.leadsTo, EX.reject))

    for flag in HUMAN_FLAGS:
        g.add((EX[flag], RDF.type, EX.Flag))
        g.add((EX[flag], EX.leadsTo, EX.human))

    seen_grades, seen_types = set(), set()
    for grade, etype, amount in read_limits():
        if grade not in seen_grades:
            g.add((EX[grade], RDF.type, EX.Grade))
            g.add((EX[grade], RDFS.label, Literal(grade)))
            seen_grades.add(grade)
        if etype not in seen_types:
            g.add((EX[etype], RDF.type, EX.ExpenseType))
            seen_types.add(etype)

        # A limit joins three things (grade, type, amount), but one triple can
        # only join two. So the limit itself becomes a node that the three hang off.
        node = EX[f"limit_{grade}_{etype}"]
        g.add((node, RDF.type, EX.Limit))
        g.add((node, EX.forGrade, EX[grade]))
        g.add((node, EX.forExpenseType, EX[etype]))
        g.add((node, EX.amountInr, Literal(amount, datatype=XSD.integer)))

        if amount > 0:
            g.add((EX[grade], EX.mayClaim, EX[etype]))

    OUT.parent.mkdir(exist_ok=True)
    g.serialize(destination=OUT, format="turtle")

    print(f"flags: {FLAG_SOURCE}")
    print(f"grades: {len(seen_grades)}  expense types: {len(seen_types)}")
    print(f"triples: {len(g)}")
    print(f"written: {OUT}")


if __name__ == "__main__":
    main()