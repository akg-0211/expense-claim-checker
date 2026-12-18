"""Chroma experiment 4: chunk size. Policy ko kitne bade tukdon mein kaatna chahiye?

small  = ek sentence ka card (header har card par)
medium = ek section ka card (jo hum abhi use karte hain)
big    = poori policy ka ek card (MiniLM 256 tokens ke baad kaat deta hai)

Sab kuch memory mein. Asli chroma_db nahi chhua jaata.
Questions: wahi 35 Way D wale. Score: wahi locked answer key.
Hit = top 3 cards mein koi bhi card jo sahi section ko 'cover' karta hai.
"""
import csv
import re

import chromadb

from src import retrieval
from src.chunking import load_policy_chunks
from src.rules import DATA_DIR

K = 3
MAX_TOKENS = 256


def read(name):
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


claims = {r["claim_id"]: r for r in read("past_claims.csv")}
key = read("policy_answer_key.csv")

# ---------------------------------------------------------------- 3 sizes banao
sections = load_policy_chunks()          # abhi wale 63 section-cards

medium = [{"id": c["id"], "text": c["text"], "covers": [c["id"]]} for c in sections]

small = []
for c in sections:
    head, _, body = c["text"].partition("\n")
    pieces = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", body) if p.strip()]
    for n, p in enumerate(pieces, 1):
        small.append({"id": f'{c["id"]}#{n}', "text": f"{head}\n{p}", "covers": [c["id"]]})

by_file = {}
for c in sections:
    by_file.setdefault(c["id"].split("::")[0], []).append(c)
big = [{"id": f, "text": "\n".join(x["text"] for x in cs), "covers": [x["id"] for x in cs]}
       for f, cs in by_file.items()]

SIZES = {"small (sentence)": small, "medium (section)": medium, "big (whole policy)": big}

# ---------------------------------------------------------------- index (memory mein)
model = retrieval._model()
tok = model.tokenizer
client = chromadb.EphemeralClient()
index = {}
for i, (name, items) in enumerate(SIZES.items()):
    col = client.create_collection(f"cs_size_{i}")
    vecs = model.encode([x["text"] for x in items], normalize_embeddings=True, batch_size=32).tolist()
    col.add(ids=[x["id"] for x in items], embeddings=vecs, documents=[x["text"] for x in items])
    index[name] = (col, {x["id"]: x for x in items})

# ---------------------------------------------------------------- 35 questions
results = {n: {} for n in SIZES}
for k in key:
    c = claims[k["claim_id"]]
    q = retrieval.embed(retrieval.policy_query(c["expense_type"], c["reason"]))      # Way D
    for name, (col, by_id) in index.items():
        ids = col.query(query_embeddings=[q], n_results=K)["ids"][0]
        results[name][k["claim_id"]] = [by_id[i] for i in ids]


def is_hit(name, k):
    covered = {s for item in results[name][k["claim_id"]] for s in item["covers"]}
    return bool(covered & set(k["right_pages"].split("|")))


print(f"hit = a top-{K} card covers a right page   |   reading load = words the reviewer must read in top {K}\n")
print(f"{'size':<19} | {'cards':>5} | {'median tokens':>13} | {'text cut off':>12} | {'hit (of ' + str(len(key)) + ')':>10} | {'words to read':>13}")
for name, items in SIZES.items():
    toks = sorted(len(tok(x["text"])["input_ids"]) for x in items)
    median = toks[len(toks) // 2]
    cut = sum(max(0, t - MAX_TOKENS) for t in toks) / sum(toks)
    hits = sum(is_hit(name, k) for k in key)
    words = sum(len(x["text"].split()) for k in key for x in results[name][k["claim_id"]]) / len(key)
    print(f"{name:<19} | {len(items):>5} | {median:>13} | {cut:>11.0%} | {hits:>10} | {words:>13.0f}")

print("\n(medium should equal 33 = experiment 1b; if not, something is off)")
print("\nmissed claims:")
for name in SIZES:
    print(f"  {name}: {[k['claim_id'] for k in key if not is_hit(name, k)]}")

print("\nexample C017 (what the top 3 cards look like; OK = covers a right page):")
k = next(x for x in key if x["claim_id"] == "C017")
right = set(k["right_pages"].split("|"))
for name in SIZES:
    print(f"\n  {name}")
    for item in results[name]["C017"]:
        ok = "OK" if set(item["covers"]) & right else "--"
        first_line = item["text"].replace("\n", " | ")[:95]
        print(f"    {ok} {item['id']:<30} {len(item['text'].split()):>4} words | {first_line}")