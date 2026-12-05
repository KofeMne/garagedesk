# Document questions

*Tymur Novikov: DevOps & document Q&A.*

When a customer asks about the shop itself ("Do you take MB WAY?", "Is it free
to cancel?", "How long is the warranty?"), the agent calls the tool
`search_shop_docs`. It returns the two or three sections of `shop_docs/` that
best match the question, and the agent answers from those only, naming the
document. If nothing matches, the tool says so and the agent suggests calling
the workshop instead of guessing.

## How it works

```
customer question ─> Gemini calls search_shop_docs("pay with MB WAY")
                          │
                          ▼
            docs_qa.search(): split shop_docs/*.md into ## sections,
            rank them with BM25, keep the top 3 above a minimum score
                          │
                          ▼
            tool result: [{document, section, text, score}, ...]
                          │
                          ▼
            Gemini answers from these sections only ("According to our price list, ...")
```

| Step | Where | Notes |
|---|---|---|
| Split | `docs_qa.split_document()` | one section per `##` heading, 14 in all; id like `price_list#payment` |
| Words | `docs_qa.tokens()` | lower case, stop words removed, a small stemmer (booking → book), and a short synonym list (guarantee → warranty, refund → deposit, Tesla → electric) |
| Rank | `docs_qa.bm25()` | BM25 with k1 = 1.5, b = 0.75; heading words count twice |
| Filter | `config.DOCS_TOP_K = 3`, `config.DOCS_MIN_SCORE = 2.0` | below the minimum score, the tool returns no section |
| Tool | `tools.search_shop_docs` | read only, like `find_booking` |
| Prompt | rule 5 in `prompts.instruction` | when to call it, answer only from the sections |

**Why BM25 and not embeddings.** The documents are small (about 1,500 tokens),
written by us, and use the same words customers use. BM25 needs no API call, so
search costs nothing, adds no delay and is tested offline. The weak spot is a
question that shares no word with the right section; the synonym list covers
the cases we found. Embeddings (`gemini-embedding`) are the next step if the
documents grow or the evaluation shows misses.

**Why not just put all four documents in the prompt.** They would fit, but then
every message pays for 1,500 extra tokens, and the model may mix rules from
different documents. Retrieval also lets us measure whether the right rule was
found, separately from whether Gemini phrased the answer well.

## Evaluation

`uv run python scripts/eval_doc_search.py` searches for each question in
`eval/doc_questions.json` (25 questions: 22 the documents answer, 3 they do not)
and writes `eval/doc_search_results.md`.

| Metric | What it means | Result |
|---|---|---|
| hit@1 | the right section comes first | 95% (21/22) |
| hit@3 | the right section is among the three the agent receives | 100% |
| MRR | mean of 1 / rank of the right section | 0.98 |
| refusals | out-of-scope questions get no section | 3/3 |

Before the synonym list (commit "rank sections with BM25"), the same set gave
hit@1 91%, hit@3 95% and MRR 0.93. "How long is the warranty on parts?" ranked
the wrong section first, and "How do I move my booking to another day?" missed
the top 3. The synonyms (guarantee → warranty, move → change, Tesla → electric)
lifted the scores to the ones above without changing the documents.

The one miss: "How do I move my booking to another day?" ranks *On the day*
first and *Changing the time* second; the agent still receives both.

**Limits.** The questions were written by the same person who tuned the synonym
list, so these numbers are optimistic. Next: run it on Ekaterina's evaluation
questions, and check the answers end to end (does Gemini answer only from the
section, and name it) on a few real conversations.

`tests/test_docs_qa.py` (9 tests) checks the split, the search, the tool, and
fails if the evaluation drops below hit@3 = 100%, hit@1 = 90% or misses a refusal.
