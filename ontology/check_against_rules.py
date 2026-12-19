"""Check the ontology agrees with the rules in src/rules.py.

The ontology is built from limits.csv and the flag lists. decide() uses the
same data in a different way. If the two ever disagree, one of them is stale.
"""
from pathlib import Path

from rdflib import Graph

from src.rules import decide

ROOT = Path(__file__).resolve().parent.parent
TTL = ROOT / "ontology" / "expenses.ttl"
PREFIX = "PREFIX ex: <http://example.org/expense#>"


def short(v):
    return str(v).rsplit("#", 1)[-1]


def verdict(grade, expense_type, amount, flags=()):
    out = decide(grade, expense_type, amount, True, True, list(flags))
    return out[0] if isinstance(out, tuple) else out


def main():
    g = Graph().parse(TTL, format="turtle")
    failures = []

    # 1. every limit the ontology holds must match what decide() does with it
    rows = g.query(PREFIX + """
        SELECT ?grade ?type ?amount WHERE {
            ?l ex:forGrade ?grade ; ex:forExpenseType ?type ; ex:amountInr ?amount .
        }
    """)
    limits = 0
    for grade, etype, amount in rows:
        grade, etype, amount = short(grade), short(etype), int(amount)
        limits += 1
        if amount == 0:
            if verdict(grade, etype, 100) != "reject":
                failures.append(f"{grade} {etype}: limit is 0 but it was not rejected")
            continue
        if verdict(grade, etype, amount) != "approve":
            failures.append(f"{grade} {etype}: {amount} should be approved")
        if verdict(grade, etype, amount * 2) != "reject":
            failures.append(f"{grade} {etype}: {amount * 2} should be rejected")

    # 2. every flag must lead to the decision the ontology claims
    rows = g.query(PREFIX + "SELECT ?flag ?decision WHERE { ?flag ex:leadsTo ?decision . }")
    flags = 0
    for flag, decision in rows:
        flag, decision = short(flag), short(decision)
        flags += 1
        got = verdict("G3", "meals", 100, [flag])
        if got != decision:
            failures.append(f"flag {flag}: ontology says {decision}, decide() says {got}")

    print(f"limits checked: {limits}")
    print(f"flags checked:  {flags}")
    if failures:
        print(f"\nMISMATCHES ({len(failures)}):")
        for f in failures:
            print("  -", f)
    else:
        print("\nall agree")


if __name__ == "__main__":
    main()