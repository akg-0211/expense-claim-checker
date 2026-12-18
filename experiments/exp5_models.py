"""Chroma experiment 5: do embedding models, English aur Hinglish questions.

Har model ka apna index (memory mein). Asli chroma_db nahi chhua jaata.
Questions: wahi 35 claims; English = Way D, Hinglish = reason Hinglish mein likha hua.
Score: wahi locked answer key (top 3 mein sahi page = hit).
"""
import csv

import chromadb

from src import retrieval
from src.chunking import load_policy_chunks
from src.rules import DATA_DIR

K = 3
MODELS = {
    "MiniLM-L6 (now)": "all-MiniLM-L6-v2",
    "multilingual-L12": "paraphrase-multilingual-MiniLM-L12-v2",
}

# Hinglish version: (reason ka English tukda, Hinglish). Order matters: 'receipt lost' pehle.
HINGLISH = [
    ("slightly over limit", "limit se thoda zyada hai"),
    ("receipt lost", "receipt kho gayi, declaration di hai"),
    ("receipt missing", "receipt nahi hai"),
    ("purpose unclear", "purpose clear nahi hai"),
    ("older than 30 days", "claim 30 din se purana hai"),
    ("guest list missing", "guest list nahi di"),
    ("mixed bill", "bill mein allowed aur prohibited dono items hain"),
    ("multiple items without separate prices", "kai items ka alag alag price nahi hai"),
    ("prior approval needed", "pehle se approval chahiye, dikhaya nahi"),
]


def hinglish_reason(reason):
    out = []
    for part in [p.strip() for p in reason.split(";")]:
        for needle, hing in HINGLISH:
            if needle in part:
                out.append(hing)
                break
        else:
            raise ValueError(f"no Hinglish for reason part: {part!r}")
    return "; ".join(out)


def read(name):
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def group(reason):
    if "receipt lost" in reason:
        return "other"
    if "over limit" in reason:
        return "over limit"
    if "receipt missing" in reason or "purpose unclear" in reason:
        return "receipt/purpose"
    return "other"


GROUPS = ["over limit", "receipt/purpose", "other"]

claims = {r["claim_id"]: r for r in read("past_claims.csv")}
key = read("policy_answer_key.csv")
pages = load_policy_chunks()                       # wahi 63 section-cards
size = {g: sum(group(k["reason"]) == g for k in key) for g in GROUPS}

print("my Hinglish (please check it):")
for needle, hing in HINGLISH:
    print(f"  {needle:<40} -> {hing}")

# ---------------------------------------------------------------- models load karo
from sentence_transformers import SentenceTransformer

models = {}
for label, name in MODELS.items():
    try:
        models[label] = SentenceTransformer(name)
    except Exception as e:                         # download fail ho to baaki chalta rahe
        print(f"\n!! could not load {name}: {type(e).__name__}: {e}")
print()

client = chromadb.EphemeralClient()
cols, info = {}, {}
for i, (label, m) in enumerate(models.items()):
    texts = [p["text"] for p in pages]
    limit = m.max_seq_length
    cut = sum(len(m.tokenizer(t)["input_ids"]) > limit for t in texts)
    info[label] = (m.get_sentence_embedding_dimension(), limit, cut)
    col = client.create_collection(f"m5_{i}", configuration={"hnsw": {"space": "cosine"}})
    col.add(ids=[p["id"] for p in pages], documents=texts,
            embeddings=m.encode(texts, normalize_embeddings=True, batch_size=32).tolist())
    cols[label] = col

print(f"{'model':<17} | {'dims':>4} | {'max tokens':>10} | pages longer than that (cut off)")
for label, (dims, limit, cut) in info.items():
    print(f"{label:<17} | {dims:>4} | {limit:>10} | {cut} of {len(pages)}")

# ---------------------------------------------------------------- 35 questions x 2 languages x models
LANGS = {
    "English": lambda c: retrieval.policy_query(c["expense_type"], c["reason"]),
    "Hinglish": lambda c: f'{c["expense_type"].replace("_", " ")} claim, {hinglish_reason(c["reason"])}',
}
questions = {lang: {k["claim_id"]: fn(claims[k["claim_id"]]) for k in key} for lang, fn in LANGS.items()}

res = {lang: {label: {} for label in models} for lang in LANGS}
for lang in LANGS:
    for label, m in models.items():
        qs = [questions[lang][k["claim_id"]] for k in key]
        vecs = m.encode(qs, normalize_embeddings=True).tolist()
        for k, v in zip(key, vecs):
            res[lang][label][k["claim_id"]] = cols[label].query(query_embeddings=[v], n_results=K)["ids"][0]


def hit(lang, label, k):
    return bool(set(res[lang][label][k["claim_id"]]) & set(k["right_pages"].split("|")))


for lang in LANGS:
    print(f"\n{lang} questions   (hit = right page in top {K})")
    print(f"{'model':<17} | {'all ' + str(len(key)):>6} | " + " | ".join(f"{g} ({size[g]})" for g in GROUPS))
    for label in models:
        row = [sum(hit(lang, label, k) for k in key)]
        row += [sum(hit(lang, label, k) for k in key if group(k["reason"]) == g) for g in GROUPS]
        print(f"{label:<17} | {row[0]:>6} | " + " | ".join(f"{n:>{len(g) + 4}}" for n, g in zip(row[1:], GROUPS)))

print("\nmissed claims:")
for lang in LANGS:
    for label in models:
        print(f"  {lang:<8} {label:<17} {[k['claim_id'] for k in key if not hit(lang, label, k)]}")

print("\nexamples (OK = a right page, -- = not):")
for cid in ["C017", "C014", "C057"]:
    k = next(x for x in key if x["claim_id"] == cid)
    right = set(k["right_pages"].split("|"))
    print(f"\n{cid} | right pages: {sorted(right)}")
    for lang in LANGS:
        print(f"   {lang} question: {questions[lang][cid]}")
        for label in models:
            tops = [("OK " if i in right else "-- ") + i for i in res[lang][label][cid]]
            print(f"      {label:<17} {tops}")