from pathlib import Path

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

DB_DIR = Path(__file__).resolve().parent.parent / "chroma_db"
COLLECTION = "policies"
TOP_K = 3
QUERIES = [
    "lunch with a client or prospect",
    "when is a receipt needed",
    "client ke saath lunch kiya",            # Hinglish: jaan-boojh ke, MiniLM English ka model hai
]

# 1) bani-banayi collection kholo: chunking/embedding dobara nahi hoti
client = chromadb.PersistentClient(path=str(DB_DIR), settings=Settings(anonymized_telemetry=False))
col = client.get_collection(COLLECTION)
print(f"collection '{COLLECTION}' khuli | count: {col.count()} (dobara embed nahi kiya)")

# 2) sawaal bhi hum khud usi MiniLM se embed karte hain jisse chunks hue the
model = SentenceTransformer("all-MiniLM-L6-v2")
q_emb = model.encode(QUERIES, show_progress_bar=False)

for q, emb in zip(QUERIES, q_emb):
    res = col.query(query_embeddings=[emb.tolist()], n_results=TOP_K,
                    include=["distances", "metadatas", "documents"])
    dists = res["distances"][0]
    print("=" * 96)
    print("QUERY:", q)
    for rank, (cid, d, meta, doc) in enumerate(
            zip(res["ids"][0], dists, res["metadatas"][0], res["documents"][0]), start=1):
        wording = doc.split("\n", 1)[1] if "\n" in doc else doc    # pehli (prefix) line hata ke asli wording
        sim = 1 - d / 2                                            # sirf unit-length vectors ke liye sahi
        print(f"{rank}. {cid:30} dist={d:.4f} sim={sim:.3f} | {meta['policy']} | {meta['section']}")
        print(f"     {wording[:110]}")
    print(f"   spread (rank{len(dists)} - rank1): {dists[-1] - dists[0]:.4f}")