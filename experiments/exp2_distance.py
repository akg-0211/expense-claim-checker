"""Chroma experiment 2: distance l2 vs cosine.

Part 1: normal vectors (sab ki length 1)  -> prediction: l2 aur cosine ka order same, l2 = 2 x cosine
Part 2: page vectors ki length random badal di -> prediction: l2 bhatakta hai, cosine nahi

Sab kuch memory mein (temporary). Tumhara asli chroma_db nahi chhua jaata.
Questions wahi 35 Way D wale (experiment 1b), score wahi locked key se.
"""
import csv

import chromadb
import numpy as np

from src import retrieval
from src.rules import DATA_DIR

K = 3


def read(name):
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


claims = {r["claim_id"]: r for r in read("past_claims.csv")}
key = read("policy_answer_key.csv")

# asli policy vectors (MiniLM ke), dobara embed nahi karte
policies, _ = retrieval._collections()
data = policies.get(include=["embeddings", "documents", "metadatas"])
ids = data["ids"]
vecs = np.array(data["embeddings"], dtype=float)

rng = np.random.RandomState(0)
factors = rng.uniform(0.3, 3.0, size=len(ids))        # har page ki nayi length
scaled = vecs * factors[:, None]

client = chromadb.EphemeralClient()


def make(name, vectors, space):
    col = client.create_collection(name, configuration={"hnsw": {"space": space}})
    col.add(ids=ids, embeddings=vectors.tolist(), documents=data["documents"], metadatas=data["metadatas"])
    return col


cols = {
    "l2": make("c_l2", vecs, "l2"),
    "cos": make("c_cos", vecs, "cosine"),
    "l2_scaled": make("c_l2_scaled", scaled, "l2"),
    "cos_scaled": make("c_cos_scaled", scaled, "cosine"),
}

res = {n: {} for n in cols}          # naam -> claim_id -> (top3 ids, distances)
for k in key:
    c = claims[k["claim_id"]]
    q = retrieval.embed(retrieval.policy_query(c["expense_type"], c["reason"]))     # Way D
    for n, col in cols.items():
        r = col.query(query_embeddings=[q], n_results=K, include=["distances"])
        res[n][k["claim_id"]] = (r["ids"][0], r["distances"][0])


def top(n, cid):
    return res[n][cid][0]


def hits(n):
    return sum(bool(set(top(n, k["claim_id"])) & set(k["right_pages"].split("|"))) for k in key)


def changed(a, b):
    return sum(top(a, k["claim_id"]) != top(b, k["claim_id"]) for k in key)


N = len(key)
print(f"PART 1: normal vectors (sab ki length 1)")
print(f"  same top 3, same order, l2 vs cosine: {N - changed('l2', 'cos')} of {N}")
print(f"  right page in top {K}:  l2 {hits('l2')} | cosine {hits('cos')}   (of {N})")
ratios = [a / b for k in key if top("l2", k["claim_id"]) == top("cos", k["claim_id"])
          for a, b in zip(res["l2"][k["claim_id"]][1], res["cos"][k["claim_id"]][1]) if b > 1e-6]
print(f"  l2 distance / cosine distance: min {min(ratios):.3f}  max {max(ratios):.3f}   (expect 2)")

print(f"\nPART 2: page vectors ki length random {factors.min():.2f} se {factors.max():.2f} tak")
print(f"  right page in top {K}:  l2 {hits('l2_scaled')} | cosine {hits('cos_scaled')}   (of {N})")
print(f"  queries whose top 3 changed vs part 1:  l2 {changed('l2_scaled', 'l2')} | cosine {changed('cos_scaled', 'cos')}")

diff = [k["claim_id"] for k in key if top("l2_scaled", k["claim_id"]) != top("l2", k["claim_id"])]
if diff:
    cid = "C017" if "C017" in diff else diff[0]
    right = set(next(k for k in key if k["claim_id"] == cid)["right_pages"].split("|"))
    print(f"\nexample {cid}  (OK = a right page, -- = not):")
    for n in ["l2", "l2_scaled", "cos_scaled"]:
        print(f"   {n:<11} {[('OK ' if i in right else '-- ') + i for i in top(n, cid)]}")