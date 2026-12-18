"""Reviewer ke liye context nikalta hai: policy chunks + milte-julte purane claims.

Ye sirf HUMAN reviewer ke kaam aata hai. decide() isse kuch nahi leta.
Heavy cheezein (MiniLM, Chroma) pehli baar zaroorat padne par load hoti hain, import par nahi.
"""
import re

from src.rules import DATA_DIR

CHROMA_DIR = DATA_DIR.parent / "chroma_db"
MODEL_NAME = "all-MiniLM-L6-v2"          # wahi jo index banate waqt use hua
TOP_K = 3

_cache = {}


def _model():
    if "model" not in _cache:
        from sentence_transformers import SentenceTransformer
        _cache["model"] = SentenceTransformer(MODEL_NAME)
    return _cache["model"]


def _collections():
    if "policies" not in _cache:
        import chromadb
        from chromadb.config import Settings
        if not CHROMA_DIR.exists():       # warna PersistentClient khaali folder bana deta
            raise FileNotFoundError(f"{CHROMA_DIR} not found - build the indexes first")
        client = chromadb.PersistentClient(path=str(CHROMA_DIR),
                                           settings=Settings(anonymized_telemetry=False))
        _cache["policies"] = client.get_collection("policies")
        _cache["claims"] = client.get_collection("past_claims")
    return _cache["policies"], _cache["claims"]


def embed(text):
    return _model().encode([text], normalize_embeddings=True)[0].tolist()


def policy_query(expense_type, reason):
    """Way D (experiment 1b): type + rules ka reason, bade numbers hata kar."""
    reason = re.sub(r"\d{3,}", "", reason or "")
    reason = re.sub(r"\s+", " ", reason).strip()
    return f'{expense_type.replace("_", " ")} claim, {reason}'


def find_context(claim_text, claim_id, k=TOP_K, policy_question=None):
    """Returns (policy_chunks, similar_claims). Dono list of dict, sabse paas wala pehle."""
    policies, claims = _collections()
    vec = embed(claim_text)               # purane claims dhundhne ke liye
    pvec = embed(policy_question) if policy_question else vec    # policy ke liye alag sawaal

    p = policies.query(query_embeddings=[pvec], n_results=k,
                       include=["documents", "metadatas", "distances"])
    policy_chunks = [
        {"id": i, "policy": m["policy"], "section": m["section"],
         "dist": round(d, 3), "text": doc}
        for i, doc, m, d in zip(p["ids"][0], p["documents"][0], p["metadatas"][0], p["distances"][0])
    ]

    # apna hi claim result mein na aaye (dev claims index mein hain)
    c = claims.query(query_embeddings=[vec], n_results=k,
                     where={"claim_id": {"$ne": claim_id}},
                     include=["documents", "metadatas", "distances"])
    similar = [
        {"claim_id": m["claim_id"], "grade": m["grade"], "expense_type": m["expense_type"],
         "decision": m["decision"], "amount": m["amount"], "reason": m["reason"],
         "dist": round(d, 3), "text": doc}
        for doc, m, d in zip(c["documents"][0], c["metadatas"][0], c["distances"][0])
    ]
    return policy_chunks, similar