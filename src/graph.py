import csv
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from src import retrieval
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
    policy_chunks: list      # reviewer ke liye: sabse relevant policy sections (Chroma 'policies')
    similar_claims: list     # reviewer ke liye: milte-julte purane claims (Chroma 'past_claims')
    policy_question: str     # policy cabinet se kya poocha gaya (reviewer ko dikhane / check ke liye)
    retrieval_note: str      # retrieval fail hua to wajah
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
    # extract fail -> seedha human ke folder (retrieve) tak; warna normal raasta
    return "retrieve" if state.get("extraction_error") else "lookup"


def lookup(state: ClaimState):
    # employee nahi mila to grade None, aur decide() use "unknown" bolke human ko bhej dega
    return {"grade": GRADES.get(state["employee_id"])}


def check_rules(state: ClaimState):
    e = state["extracted"]
    decision, reason = decide(state["grade"], e["expense_type"], e["amount"],
                              e["has_receipt"], e["purpose_clear"], flags=e["flags"])
    return {"decision": decision, "reason": reason}


def route(state: ClaimState):
    # sirf human wale claims retrieve se guzarte hain; auto approve/reject nahi
    return "retrieve" if state["decision"] == "human" else "finalize"


def retrieve(state: ClaimState):
    """Reviewer ka folder banata hai. Fail hua to khaali folder + wajah; claim phir bhi human ko jaata hai."""
    try:
        extracted, reason = state.get("extracted"), state.get("reason")
        question = None                   # extraction fail hua to type/reason nahi, claim text se poochenge
        if extracted and reason:
            question = retrieval.policy_query(extracted["expense_type"], reason)
        policy_chunks, similar = retrieval.find_context(
            state["claim_text"], state["claim_id"], policy_question=question)
        return {"policy_chunks": policy_chunks, "similar_claims": similar,
                "policy_question": question or "(claim text)"}
    except Exception as e:                # fail-safe: retrieval ki wajah se claim atakna nahi chahiye
        return {"policy_chunks": [], "similar_claims": [],
                "retrieval_note": f"retrieval unavailable: {type(e).__name__}: {e}"}

def human_review(state: ClaimState):
    if state.get("extraction_error"):     # rules tak pahunche hi nahi
        reason = f"extraction failed: {state['extraction_error']}"
        out = {"decision": "human", "reason": reason, "final_note": f"sent to human reviewer: {reason}"}
    else:
        out = {"final_note": f"sent to human reviewer: {state['reason']}"}
    if state.get("retrieval_note"):
        out["final_note"] += f" [{state['retrieval_note']}]"
    return out


def finalize(state: ClaimState):
    return {"final_note": f"auto-{state['decision']}: {state['reason']}"}


# ---------------------------------------------------------------- Graph
def build_graph(extract_node=None, retrieve_node=None):
    g = StateGraph(ClaimState)
    g.add_node("extract", extract_node or extract_llm)
    g.add_node("lookup", lookup)
    g.add_node("check_rules", check_rules)
    g.add_node("retrieve", retrieve_node or retrieve)
    g.add_node("human_review", human_review)
    g.add_node("finalize", finalize)

    g.add_edge(START, "extract")
    g.add_conditional_edges("extract", route_after_extract, ["lookup", "retrieve"])
    g.add_edge("lookup", "check_rules")
    g.add_conditional_edges("check_rules", route, ["retrieve", "finalize"])
    g.add_edge("retrieve", "human_review")
    g.add_edge("human_review", END)
    g.add_edge("finalize", END)
    return g.compile()