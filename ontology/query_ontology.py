"""Ask questions of the ontology with SPARQL.

SPARQL is pattern matching over triples: you write the shape you are looking
for, leave blanks as ?variables, and it fills them in from the facts.
"""
from pathlib import Path

from rdflib import Graph

ROOT = Path(__file__).resolve().parent.parent
TTL = ROOT / "ontology" / "expenses.ttl"

PREFIX = "PREFIX ex: <http://example.org/expense#>"

QUERIES = [
    ("Which grades may claim client entertainment?", """
        SELECT ?grade WHERE {
            ?grade ex:mayClaim ex:client_entertainment .
        } ORDER BY ?grade
    """),
    ("What is the meal limit for each grade?", """
        SELECT ?grade ?amount WHERE {
            ?limit ex:forGrade ?grade ;
                   ex:forExpenseType ex:meals ;
                   ex:amountInr ?amount .
        } ORDER BY ?grade
    """),
    ("Which flags lead to a reject?", """
        SELECT ?flag WHERE {
            ?flag ex:leadsTo ex:reject .
        } ORDER BY ?flag
    """),
]


def short(value):
    """Strip the namespace so the output is readable."""
    return str(value).rsplit("#", 1)[-1]


def main():
    g = Graph().parse(TTL, format="turtle")
    for question, body in QUERIES:
        print(f"\n{question}")
        for row in g.query(PREFIX + body):
            print("  ", "  ".join(short(v) for v in row))


if __name__ == "__main__":
    main()