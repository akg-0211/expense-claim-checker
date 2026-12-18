from pathlib import Path

import chromadb
import numpy as np
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

from src.chunking import load_policy_chunks

DB_DIR = Path(__file__).resolve().parent.parent / "chroma_db"
COLLECTION = "policies"

# 1) chunks + embeddings (har baar dobara bante hain: 63 chunks ke liye kuch second ka kaam)
chunks = load_policy_chunks()
texts = [c["text"] for c in chunks]
model = SentenceTransformer("all-MiniLM-L6-v2")
emb = model.encode(texts, show_progress_bar=False)          # shape (63, 384)
print(f"chunks: {len(chunks)} | embeddings shape: {emb.shape}")
print(f"norm (lambai) of first vector: {np.linalg.norm(emb[0]):.4f}")

# 2) collection saaf karke dobara banao, phir sab chunks daalo
client = chromadb.PersistentClient(path=str(DB_DIR), settings=Settings(anonymized_telemetry=False))
try:
    client.delete_collection(COLLECTION)
except Exception:
    pass                                                     # pehli baar chalane par collection hoti hi nahi
col = client.create_collection(name=COLLECTION)              # metric ko hum chhedte nahi: default dekhna hai
col.add(
    ids=[c["id"] for c in chunks],
    documents=texts,
    embeddings=emb.tolist(),
    metadatas=[c["metadata"] for c in chunks],
)
print(f"collection '{COLLECTION}' count: {col.count()}")
print("collection configuration:", col.configuration)

# 3) distance ka saboot: ek chunk ko query bana ke, Chroma ka distance vs numpy ke 3 formula
ids = [c["id"] for c in chunks]
src = ids.index("01_meals::7")                               # 'Meals with clients' wala chunk
res = col.query(query_embeddings=[emb[src].tolist()], n_results=6, include=["distances"])
print("-" * 86)
print(f"query = chunk {ids[src]}")
print(f"{'rank':>4} {'id':30} {'chroma':>9} {'cosine':>9} {'L2':>9} {'sq_L2':>9}  closest formula")

tally = {}
for rank, (cid, dist) in enumerate(zip(res["ids"][0], res["distances"][0]), start=1):
    a, b = emb[src].astype(np.float64), emb[ids.index(cid)].astype(np.float64)
    cos = 1 - a @ b / (np.linalg.norm(a) * np.linalg.norm(b))
    l2 = np.linalg.norm(a - b)
    sq = l2 ** 2
    cands = {"cosine": cos, "L2": l2, "sq_L2": sq}
    best = min(cands, key=lambda k: abs(cands[k] - dist))
    if cid != ids[src]:                                      # khud se khud ka distance ~0 hota hai, usse kuch pata nahi chalta
        tally[best] = tally.get(best, 0) + 1
    print(f"{rank:>4} {cid:30} {dist:>9.4f} {cos:>9.4f} {l2:>9.4f} {sq:>9.4f}  {best}")

print("-" * 86)
print("formula jo Chroma ke number se milta hai (khud wale row ke bina):", tally)