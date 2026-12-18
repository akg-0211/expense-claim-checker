import csv
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from src.extract import extract_claim
from src.rules import DATA_DIR, decide


# ---------------------------------------------------------------- State
class ClaimState(TypedDict, total=False):
    claim_id: str
    employee_id: str
    claim_text: str
    extracted: dict          # amount, expense_type, has_receipt, purpose_clear, flags
    extraction_error: str    # extract fail hua to yahan wajah
    grade: str
    similar_claims: list     # (c) mein Chroma bharega
    decision: str
    reason: str
    final_note: str


# ------------------------------------------------ data (abhi sab CSV se)
def _read(name):
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


GRADES = {e["employee_id"]: e["grade"] for e in _read("employees.csv")}
# ORACLE = sahi jawab pehle se pata hai. Sirf b1 ke stub extract ke liye.
ORACLE = {r["claim_id"]: r for r in _read("past_claims.csv") + _read("test_claims.csv")}


# ---------------------------------------------------------------- Nodes
def extract_oracle(state: ClaimState):
    """b1 ka stub: CSV se sahi fields utha leta hai. Wiring test ke liye rakha hai."""
    row = ORACLE[state["claim_id"]]
    return {"extracted": {
        "amount": int(row["amount"]),
        "expense_type": row["expense_type"],
        "has_receipt": row["has_receipt"] == "True",
        "purpose_clear": row["purpose_clear"] == "True",
        "flags": [f for f in row["flags"].split("|") if f],
    }}


def extract_llm(state: ClaimState):
    extracted, error = extract_claim(state["claim_text"])
    if error:
        return {"extraction_error": error}
    return {"extracted": extracted}


def route_after_extract(state: ClaimState):
    return "human_review" if state.get("extraction_error") else "lookup"


def lookup(state: ClaimState):
    # employee nahi mila to grade None, aur decide() use "unknown" bolke human ko bhej dega
    return {"grade": GRADES.get(state["employee_id"])}


def retrieve(state: ClaimState):
    return {"similar_claims": []}      # (c) mein Chroma


def check_rules(state: ClaimState):
    e = state["extracted"]
    decision, reason = decide(state["grade"], e["expense_type"], e["amount"],
                              e["has_receipt"], e["purpose_clear"], flags=e["flags"])
    return {"decision": decision, "reason": reason}


def route(state: ClaimState):
    return "human_review" if state["decision"] == "human" else "finalize"


def human_review(state: ClaimState):
    if state.get("extraction_error"):     # rules tak pahunche hi nahi
        reason = f"extraction failed: {state['extraction_error']}"
        return {"decision": "human", "reason": reason, "final_note": f"sent to human reviewer: {reason}"}
    return {"final_note": f"sent to human reviewer: {state['reason']}"}


def finalize(state: ClaimState):
    return {"final_note": f"auto-{state['decision']}: {state['reason']}"}


# ---------------------------------------------------------------- Graph
def build_graph(extract_node=None):
    g = StateGraph(ClaimState)
    g.add_node("extract", extract_node or extract_llm)
    g.add_node("lookup", lookup)
    g.add_node("retrieve", retrieve)
    g.add_node("check_rules", check_rules)
    g.add_node("human_review", human_review)
    g.add_node("finalize", finalize)

    g.add_edge(START, "extract")
    g.add_conditional_edges("extract", route_after_extract, ["lookup", "human_review"])
    g.add_edge("lookup", "retrieve")
    g.add_edge("retrieve", "check_rules")
    g.add_conditional_edges("check_rules", route, ["human_review", "finalize"])
    g.add_edge("human_review", END)
    g.add_edge("finalize", END)
    return g.compile()