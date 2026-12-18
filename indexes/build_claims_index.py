import csv
from pathlib import Path

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

from src.rules import DATA_DIR

DB_DIR = Path(__file__).resolve().parent.parent / "chroma_db"
COLLECTION = "past_claims"
DEMO_ID = "C013"                       # G1 ka prospect-lunch claim (reject hua tha)

# 1) data: sirf 100 past claims. Test claims kabhi index mein nahi jaate (label leakage).
with open(DATA_DIR / "employees.csv", newline="", encoding="utf-8") as f:
    GRADE = {r["employee_id"]: r["grade"] for r in csv.DictReader(f)}     # grade ka single source of truth
with open(DATA_DIR / "past_claims.csv", newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

ids = [r["claim_id"] for r in rows]
texts = [r["claim_text"] for r in rows]           # sirf text embed hota hai: decision/amount nahi
metas = [{
    "claim_id": r["claim_id"],
    "grade": GRADE[r["employee_id"]],
    "expense_type": r["expense_type"],
    "decision": r["decision"],
    "amount": int(r["amount"]),                   # number ki tarah, taaki range filter ho sake
    "reason": r["reason"],
} for r in rows]

# 2) embed + collection (har baar saaf karke dobara)
model = SentenceTransformer("all-MiniLM-L6-v2")
emb = model.encode(texts, show_progress_bar=False)
print(f"past claims: {len(rows)} | embeddings shape: {emb.shape}")

client = chromadb.PersistentClient(path=str(DB_DIR), settings=Settings(anonymized_telemetry=False))
try:
    client.delete_collection(COLLECTION)
except Exception:
    pass
col = client.create_collection(name=COLLECTION)
col.add(ids=ids, documents=texts, embeddings=emb.tolist(), metadatas=metas)
print(f"collection '{COLLECTION}' count: {col.count()} | collections in db: {[c if isinstance(c, str) else c.name for c in client.list_collections()]}")
for g in ("G1", "G5"):
    print(f"{g} ke claims: {len(col.get(where={'grade': g})['ids'])} / {col.count()}")


def show(title, where):
    q = emb[ids.index(DEMO_ID)].tolist()
    res = col.query(query_embeddings=[q], n_results=5, where=where,
                    include=["distances", "metadatas", "documents"])
    print("=" * 110)
    print(title)
    print(f"  results mile: {len(res['ids'][0])} | khud ({DEMO_ID}) result mein: {DEMO_ID in res['ids'][0]}")
    for rank, (cid, d, m, doc) in enumerate(zip(res["ids"][0], res["distances"][0],
                                                res["metadatas"][0], res["documents"][0]), start=1):
        print(f"  {rank}. {cid} dist={d:.3f} | {m['grade']} {m['expense_type']:20} {m['decision']:7} Rs{m['amount']:>6} | {doc[:62]}")


print("=" * 110)
print(f"QUERY = {DEMO_ID}: {texts[ids.index(DEMO_ID)]}")
print(f"        (grade {metas[ids.index(DEMO_ID)]['grade']}, decision {metas[ids.index(DEMO_ID)]['decision']})")
show("A) koi filter nahi: dekho khud wala claim wapas aata hai ya nahi", None)
show("B) khud ko hata ke (claim_id != C013)", {"claim_id": {"$ne": DEMO_ID}})
show("C) khud ko hata ke + grade == G1 (query ka apna grade)", {"$and": [{"claim_id": {"$ne": DEMO_ID}}, {"grade": "G1"}]})
show("D) khud ko hata ke + grade == G5 (alag grade: filter ka dabaav dekho)", {"$and": [{"claim_id": {"$ne": DEMO_ID}}, {"grade": "G5"}]})