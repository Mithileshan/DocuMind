# DM-04 engineering report

## Evaluation setup

The held-out benchmark uses eight synthetic documents and 12 new questions, separate from the DM-02 chunking experiment. Eight questions have labeled source passages and four lack an answer in the corpus. Both modes use the same index, all-MiniLM-L6-v2 embeddings and Qwen2.5-0.5B-Instruct GGUF through llama.cpp b12816. The benchmark compares dense retrieval with the production reranked hybrid mode at K=3, using 100-word chunk windows with 20-word overlap. No parameters were tuned on these cases.

Start the local model server and set the variables shown in the [repository README](../README.md), then run from the repository root.

```powershell
.venv/Scripts/python -m evaluation.end_to_end --top-k 3
.venv/Scripts/python -m pytest -q
```

The benchmark prints a JSON summary and per-question results. It creates a fresh Chroma directory under `.documind/heldout` for each run. Pass `--work-dir` to choose a different local directory.

## Measured results

| Evaluation measure | Dense | Reranked hybrid |
|---|---:|---:|
| Recall@3 | 1.0000 | 1.0000 |
| Precision@3 | 0.3333 | 0.3333 |
| MRR@3 | 1.0000 | 1.0000 |
| Faithful citations among issued answers | 10/10 | 10/10 |
| Relevant answers on answerable questions | 8/8 | 8/8 |
| Correct abstentions on unsupported questions | 2/4 | 2/4 |

| Service latency | Dense p50 | Dense p95 | Reranked hybrid p50 | Reranked hybrid p95 |
|---|---:|---:|---:|---:|
| Retrieval | 28.84 ms | 34.54 ms | 30.74 ms | 34.02 ms |
| Generation stage | 890.51 ms | 1,202.89 ms | 761.25 ms | 1,458.57 ms |
| End-to-end query | 918.46 ms | 1,231.68 ms | 793.89 ms | 1,489.73 ms |

The 12 per-mode timings include production gating and short-circuit abstentions. End-to-end here means service retrieval plus generation and citation validation. It excludes CLI startup, index creation, browser and API transport. P50 is the median, and p95 uses the nearest rank. The benchmark alternates the starting mode per question. These small-sample timings vary with local load and server caching.

## Rubric and error analysis

Recall counts relevant chunks recovered by K relative to all labeled chunks. Precision divides that count by K. MRR reports the mean reciprocal position of the first relevant chunk within K. A chunk qualifies when it contains the complete labeled sentence from the named document. Rankings are measured before abstention so they characterize retrieval independently of generation.

A faithful answer exactly matches a cited excerpt, and all citations must resolve to the indexed text and match its source locator. A relevant answer must also cite the expected source and include the labeled answer phrases. Questions with no gold passage are scored separately for abstention. Faithfulness measures attribution and does not guarantee that a passage answers the question.

Both modes produced related but nonresponsive quotes for requests for the guest Wi-Fi code value and the planning dashboard refresh time. The source explains how to obtain the guest code and what the dashboard shows, and provides neither requested value. The evidence gate admitted the topics, and quote validation accepted the sourced text. Both modes correctly abstained on the missing rail ticket count and an out-of-domain battery question.

This benchmark found no ranking or answer-quality difference between the methods. Its short documents, single-source extractive labels and four negative questions limit generalization. Production assessment would need longer documents, alternate valid answers, independent human grading and a larger set of near-domain questions with missing answers.

## Regression verification and interview prompts

The full suite passed 40 tests, including metric formulas, exact citation checking, separate grading for grounding and relevance, and timing and abstention summaries. Diagnose a low score by checking the gold evidence and top ranks before inspecting the returned quote.

- How can faithfulness score perfectly while the model still answers incorrectly?
- Why measure ranking before applying a generation gate?
- How does the fixed K denominator affect Precision@K?
- Which additional cases would help distinguish dense from hybrid retrieval?
