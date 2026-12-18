from collections import defaultdict

from sentence_transformers import SentenceTransformer

from src.chunking import load_policy_chunks

chunks = load_policy_chunks()
files = {c["metadata"]["file"] for c in chunks}
print(f"policy chunks: {len(chunks)} from {len(files)} files")

model = SentenceTransformer("all-MiniLM-L6-v2")
limit = model.max_seq_length
print(f"model max_seq_length: {limit} | vector size: {model.get_sentence_embedding_dimension()}")
print("-" * 78)
print(f"{'id':28} {'words':>5} {'tokens':>6}  section")

over = []
for c in chunks:
    c["tokens"] = len(model.tokenizer(c["text"])["input_ids"])   # [CLS]/[SEP] bhi gine jaate hain
    note = "   <-- limit se upar: aakhir kat jaayega" if c["tokens"] > limit else ""
    if note:
        over.append(c["id"])
    print(f"{c['id']:28} {len(c['text'].split()):>5} {c['tokens']:>6}  {c['metadata']['section']}{note}")

print("-" * 78)
print(f"max tokens in a chunk: {max(c['tokens'] for c in chunks)} (limit {limit}) | over limit: {over or 'none'}")

by_section = defaultdict(list)
for c in chunks:
    by_section[c["metadata"]["section"]].append(c["metadata"]["file"])
dups = {s: f for s, f in by_section.items() if len(f) > 1}
print("same section header in several files:", dups or "none")

print("-" * 78)
print("SAMPLE (pehla chunk, jaisa embed hoga):")
print(chunks[0]["text"])
unclear = [c for c in chunks if "unclear" in c["text"].lower()]
print("-" * 78)
print("chunks jinme 'unclear' shabd hai:", [c["id"] for c in unclear] or "none")
for c in unclear[:1]:
    print(c["text"])