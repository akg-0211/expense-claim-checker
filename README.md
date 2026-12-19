# Expense Claim Checker

A small agent that reads an expense claim and returns **approve**, **reject** or **human review**, with a reason.

I built it to learn **LangGraph** and **vector databases (Chroma)** by doing, and to be able to explain every part honestly. All data (employees, claims, policies) is **made up**. This is a learning project, not a production system.

**In short**
- The AI reads, Python decides: Gemini turns the claim text into fields, and plain Python rules make the decision.
- Chroma (a vector database) never decides. It only prepares a folder of policy pages and similar past claims for the human reviewer.
- Any failure goes to a person. Nothing is silently approved.
- On my 30 test claims: **28 correct, 0 false approves**, and the 2 misses went to a human. One run, small set, already seen once, so treat it as a sanity check, not a benchmark (details below).

## How it works

```mermaid
flowchart TD
    A([claim text]) --> B["extract<br/>Gemini reads the claim"]
    B -->|ok| C["lookup<br/>employee grade"]
    B -->|extraction failed| R
    C --> D["check_rules<br/>plain Python: limits, receipts, flags"]
    D -->|approve or reject| F["finalize"]
    D -->|human| R["retrieve<br/>Chroma: 3 policy pages + 3 similar claims"]
    R --> H["human_review"]
    F --> E([done])
    H --> E

    classDef llm fill:#0F7B8A,color:#fff,stroke:#0F7B8A
    classDef py fill:#1F2A44,color:#fff,stroke:#1F2A44
    classDef db fill:#B45F06,color:#fff,stroke:#B45F06
    classDef human fill:#2E7D32,color:#fff,stroke:#2E7D32
    class B llm
    class C,D,F py
    class R db
    class H human
```

Colours: teal = Gemini, navy = plain Python, orange = Chroma, green = human.

### Example (real output from `python -m runs.run_b2 demo`)

| Claim (made-up) | Decision | Reason given |
|---|---|---|
| "Dinner with ClientCo procurement team, paid 2830 rs from my pocket. Guest list attached. receipt laga diya hai." | approve | within limit, receipt ok, purpose clear |
| "Team lunch after sprint release. Total Rs 1900. Receipt attached." | reject | amount 1900 exceeds limit 800 by more than 10% |
| "misc expense. Total Rs 790. receipt nahi hai." | human | extraction failed: expense type unclear from text |

The last row is the safety path: Gemini could not tell what the expense was, so the claim went to a person. On these 6 demo claims the final decision was right 6 of 6, with 1 extraction failure sent to a human.

- **The LLM only reads. Python decides.** Gemini turns free text into fields; `src/rules.py` makes the decision, so the same input always gives the same verdict and the rules can be tested.
- **Chroma never decides.** It prepares a folder for the human reviewer: the 3 most relevant policy sections (`policies` collection) and the 3 most similar past claims (`past_claims` collection).
- **Every failure goes to a human.** Unreadable claim, unknown flag, failed retrieval: the claim is sent to a person, never silently approved.

### The rules (`src/rules.py`)

Precedence: **reject beats human beats approve.**

- **Reject:** prohibited item, not-reimbursable item, duplicate claim, expense type not allowed for the grade, or amount more than 10% over the limit.
- **Human:** amount up to 10% over the limit, receipt missing above INR 500, unclear purpose, guest list missing, mixed bill, claim older than 30 days, lost receipt with declaration, prior approval missing, items without separate prices.
- **Approve:** everything else.

Limits per grade (G1 to G5) and expense type (meals, travel, hotel, equipment, client entertainment) are in `data/limits.csv`. Flags come from a fixed list; an unknown flag raises an error.

## Data (all made up)

- 20 employees, 5 grades
- 100 past claims (35 approve, 35 human, 30 reject), 30 test claims (18 normal, 8 boundary, 4 trap)
- 8 policy documents, split into 63 chunks. Each chunk starts with `Policy: <title> | Section: <header>` so a sentence like "the limit is 1500" always says what it is a limit for.

## Folders

```
src/          rules, extraction, LLM call, chunking, retrieval, the LangGraph flow
data/         CSVs and policy documents
claims/       generators for the made-up claims
checks/       small sanity checks for data, rules, flags and leakage
indexes/      build the two Chroma collections, query them
experiments/  the five Chroma experiments and their answer key
runs/         run the graph (with answer-key extraction, with Gemini, with retrieval)
```

## Setup (Windows PowerShell)

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` file in the project root (it is git-ignored):

```
GEMINI_API_KEY=your-key
```

## Run

Always from the project root, with `python -m`:

```
python -m indexes.build_policy_index     # builds chroma_db/ locally (git-ignored)
python -m indexes.build_claims_index
python -m experiments.build_answer_key   # writes data/policy_answer_key.csv

python -m runs.run_b1                    # wiring test, no Gemini: uses the correct fields from the CSV
python -m runs.run_c5                    # same plus Chroma folders, 4 checks
python -m runs.run_b2 demo               # real Gemini on 6 claims
python -m runs.run_b2 past 50            # real Gemini on 50 past claims
python -m runs.run_b2 test               # real Gemini on the 30 test claims
```

## Results (read the caveats)

### Decisions

| Set | Result | Notes |
|---|---|---|
| 100 past claims (dev) | 98 of 100 in one run | I used this set while building, so treat it as optimistic. |
| 30 test claims | 28 of 30 in one run | 0 false approves, 0 false rejects, 2 extra human reviews (safe). |

Caveats:
- **The test set is not a clean holdout.** I ran it once during development (27 of 30) before this run.
- **Small samples.** With 30 claims the plausible range for 28 of 30 is roughly 79% to 98%.
- **Gemini varies by 1 or 2 claims between runs** even at temperature 0, and the model that answers (`gemini-3.5-flash-lite`) is not the one requested (`gemini-2.5-flash`).
- **Rules cannot catch a wrong reading.** If Gemini misses a flag or picks the wrong expense type, the rules decide correctly on wrong input.
- Three test claims share an ambiguous template ("Breakfast with vendor rep before audit"). Gemini typed them as client entertainment; the label says meals. The Meals policy itself says an unclear client meal goes to review, so the agent's behaviour is arguably right. I did not relabel after seeing results.

### The five Chroma experiments

All on the 35 human past claims, scored against an answer key (which policy pages a reviewer should see) that I fixed before running any variant. Hit = a right page is in the top 3.

| # | Question | Result | Takeaway |
|---|---|---|---|
| 1 | How to ask the policy index? | claim text 15, plus the rule reason 26, plus a metadata filter 28, type + reason without numbers 33 (of 35) | The reason the rules gave is the signal; numbers in the query hurt. The last variant was designed after seeing failures on the same claims, so 33 is optimistic. |
| 2 | l2 vs cosine distance | identical rankings (35 of 35); l2 is exactly 2x cosine. With vector lengths scrambled, l2 fell 33 to 22, cosine stayed 33 | MiniLM vectors have length 1, so the choice does not matter here. Cosine is the safe default. |
| 3 | Trap claims (one detail changed) | A claim with the amount multiplied by 10 sits 0.006 from its original (a normal neighbour is 0.238). Copying the nearest claim's decision was right in 9 of 35 | Semantic search finds look-alikes, not same-answers. This is why rules decide. |
| 4 | Chunk size | sentence 30, section 33, whole policy 35 | Whole-policy chunks "hit" only because they are huge: 6x more to read and 32% of the text past MiniLM's 256-token limit. Section level is the best balance. |
| 5 | Embedding model and Hinglish | MiniLM-L6: 33 English, 28 Hinglish. Multilingual MiniLM: 30 and 27 | The multilingual model did not help. Hinglish questions cost about 5 hits. Tested with code-mixed questions only. |

Other things learned: Chroma's default distance is squared L2; MiniLM truncates at 256 tokens; a metadata filter is all-or-nothing and still returns the least-bad results with no warning; there is no fixed "good similarity" cutoff.

## Where each fact lives

A fact can sit in the ontology, in the retrieval index, or in the prompt.
Putting it in the wrong one causes different bugs, so this is the reasoning:

| Fact | Lives in | Why there |
|---|---|---|
| Spending limits (5 grades x 5 expense types) | Ontology, `ontology/expenses.ttl` | Exact numbers. They must be looked up, never recalled by a model. |
| Which expense types a grade may claim at all | Ontology | A fixed-shape yes/no fact, queryable in one line of SPARQL. |
| Flag to decision mapping (9 flags) | Ontology and `src/rules.py` | The rules enforce it, the ontology makes it queryable. `ontology/check_against_rules.py` proves the two agree. |
| Policy wording and worked examples | Chroma, 63 section chunks | Paragraphs a human reviewer reads. Reducing them to short facts would throw away the reasoning. |
| Employee grades and past claim outcomes | SQLite, read through the MCP server | Looked up exactly by id. No guessing and no similarity involved. |
| Similar past claims, by wording | Chroma, `past_claims` collection | Only useful as "cases that look like this one", which is what vector search is for. |
| What to extract from a claim, and to answer "unclear" instead of guessing | Prompt | Behaviour, not knowledge. |

**Honest note.** For a project this small, `limits.csv` already does everything the
ontology does, and the agent never reads the ontology at all. I built it to learn
RDF and SPARQL, and to work out where each kind of fact belongs. It would start
paying off with many more rules, or when people other than the author need to
query them.

## MCP server

`mcp_server/server.py` exposes two read-only tools over a SQLite copy of the data:
`get_employee(employee_id)` and `find_past_claims(expense_type, decision, limit)`.
Tool names come from the function names, descriptions from the docstrings, and the
input schemas from the type hints. Transport is stdio, so the client launches the
server as a child process.

`mcp_server/try_client.py` is a small client that does the whole exchange: handshake,
`tools/list`, then `tools/call`. Run it to see what connecting actually involves.

The SQLite query has a retry with backoff for `database is locked`. In a
single-process read-only setup this never fires; it is defensive code, not
something observed.

```
python -m mcp_server.build_db           # rebuild data/expenses.db from the CSVs
python -m mcp_server.try_client         # connect and call both tools

python -m ontology.build_ontology       # write ontology/expenses.ttl
python -m ontology.query_ontology       # three SPARQL questions
python -m ontology.check_against_rules  # ontology vs decide(): must agree
```

## Limitations

- Claims are generated from templates, so they are much more uniform than real claims. Template twins also make retrieval on the dev set look better than it would be in real life.
- The policy query was designed on the same 35 claims it is scored on, and the answer key is built from the same reason words the query uses. Treat 33 of 35 as a ceiling.
- The similar-claims search (the other half of the reviewer folder) is untested. For an over-limit claim it mostly shows approved claims of the same type.
- Fully Hinglish questions were not tested.
- No production concerns: no authentication, no personal data handling, no monitoring.


