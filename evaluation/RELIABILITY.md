# DocuMind reliability evaluation

The original 12-question held-out run remains in [end_to_end.py](end_to_end.py). This benchmark adds a separate synthetic corpus and a frozen 60-question holdout. The seven-question development fixture uses distinct documents and questions. Use development cases to adjust behavior, then run the unchanged holdout against each revision being compared.

## Run

Use the repository's installed Python environment, a warm local embedding cache, and a running llama.cpp server with the model alias configured in the environment.

```powershell
$env:DOCUMIND_LLM_URL = 'http://127.0.0.1:18081/v1'
$env:DOCUMIND_LLM_MODEL = 'documind-local'
$env:DOCUMIND_MODEL_CACHE = '.runtime/models'
.venv/Scripts/python.exe -m evaluation.reliability --output .runtime/reliability-results.json
```

For development, pass `--fixture evaluation/reliability_dev_cases.json`. Use `--top-k` to change the retrieval cutoff. Baseline and candidate runs should use identical fixtures, cutoff, embedding weights, generation model and runtime settings. To run an archived baseline, set `PYTHONPATH` to the baseline's extracted `src` directory and check the imported `documind.__file__` before launching the same command. Raw per-case responses and timing stay in the ignored runtime directory.

## Scoring

- Retrieval scores use ranking before the evidence gate. Recall counts required evidence groups recovered, treating overlap copies of a passage as alternatives. Precision uses a fixed cutoff denominator. MRR uses the rank of the first relevant chunk. These scores use answerable questions.
- Answer correctness checks for every labeled answer atom using case-insensitive phrase matching. Citation correctness requires valid chunk identity, source locator, and a real source excerpt matching a labeled answer atom for each required passage. Fully supported answers pass both checks on the same response. For compound questions, both source documents must be represented.
- Unsupported and unresolved-ambiguity abstentions are separate counts. An abstention must produce no answer and no citations. Answerable ambiguity belongs in the regular answer scores.
- Latency reports p50 and p95 for retrieval, generation and end-to-end `service.query` across all cases. Exclusive generation timing includes answer validation. The ranking pass used to calculate retrieval metrics is outside the timed service call.
- Automatic phrase checks can miss valid variations or count statements with the right answer atoms in the wrong relation. The corpus contains synthetic short policy passages, so its scores describe this fixture and local model. Review case responses before generalizing to long, conflicting, or live enterprise documents.


## Recorded benchmark

Both runs used the frozen holdout (SHA-256 `107c780672bc7f1bc7b893f95ce514abac6b4ee1ace58d181797cfd7b8254f38`), 24 indexed chunks, a cutoff of 3, MiniLM embeddings and the same live llama.cpp model. The baseline source came from commit `9012c1a`. The evidence-validation candidate was frozen before its held-out run.

| Mode | Recall@3 | Precision@3 | MRR@3 | Correct answers | Correct citations | Fully supported answers | Unsupported abstentions | Unresolved ambiguity abstentions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dense | 0.9697 | 0.4040 | 0.9697 | 22 → 24 / 33 | 22 → 24 / 33 | 22 → 24 / 33 | 2 → 12 / 24 | 0 → 2 / 3 |
| Hybrid | 1.0000 | 0.4141 | 0.9495 | 21 → 23 / 33 | 21 → 23 / 33 | 21 → 23 / 33 | 2 → 12 / 24 | 0 → 2 / 3 |
| Reranked | 1.0000 | 0.4141 | 0.9646 | 22 → 24 / 33 | 22 → 24 / 33 | 22 → 24 / 33 | 2 → 12 / 24 | 0 → 2 / 3 |

Each arrow shows baseline → candidate. Prequalification retrieval scores were identical across revisions, so the table lists each ranking score once.

| Mode and revision | Retrieval p50/p95 (ms) | Generation p50/p95 (ms) | End-to-end p50/p95 (ms) |
|---|---:|---:|---:|
| Dense baseline | 31.94 / 37.57 | 641.15 / 1046.47 | 671.89 / 1085.86 |
| Dense candidate | 32.44 / 64.20 | 567.17 / 1203.12 | 597.57 / 1267.32 |
| Hybrid baseline | 34.70 / 40.27 | 661.74 / 1030.67 | 696.82 / 1072.48 |
| Hybrid candidate | 35.66 / 68.27 | 539.67 / 1270.04 | 575.45 / 1335.14 |
| Reranked baseline | 34.80 / 40.48 | 630.90 / 1232.99 | 664.88 / 1273.47 |
| Reranked candidate | 34.92 / 67.92 | 559.71 / 1146.67 | 594.74 / 1220.06 |

The candidate missed the 90% unsupported abstention target in all three modes. Manual review of reranked failures found 12 unsupported answers that quoted genuine text about a different attribute and one unresolved query that selected a policy without enough scope. Of nine answerable failures, six abstained and three provided partial compound answers. The reranked candidate fully supported 4 of 8 compound answers, 7 of 11 paraphrased answers, 12 of 13 direct answers and the single resolved-ambiguity answer. The low sample counts for the ambiguity categories limit what can be inferred from them.

## Conservative follow-up

A second candidate, developed using separate examples and aggregate failure categories, added requested-field checks, type constraints and stricter compound handling. The same frozen 60-question fixture was used to measure the trade-off. Ranking scores stayed identical because neither candidate changed ranking on the benchmark's full-question retrieval pass.

| Mode | Correct answers | Correct citations | Unsupported abstentions | Ambiguity abstentions | End-to-end p50 / p95 |
|---|---:|---:|---:|---:|---:|
| Dense | 18/33 | 18/33 | 21/24 | 2/3 | 33.89 / 832.75 ms |
| Hybrid | 17/33 | 17/33 | 21/24 | 2/3 | 36.62 / 939.19 ms |
| Reranked | 18/33 | 18/33 | 21/24 | 2/3 | 36.88 / 946.02 ms |

Reranked retrieval achieved 1.0000 Recall@3 and 0.9646 MRR@3. It gained 0.0151 MRR over hybrid and trailed dense by 0.0051. Hybrid and reranking each recovered all required passage groups. Even this best-case recall could not compensate for evidence qualification that either rejected the relevant span or accepted the wrong attribute. Reranking's lexical coverage and proximity features overlap with BM25, and three-candidate output on 24 short chunks leaves limited room to improve. The change in correctness across retrieval modes was one case.

The stricter candidate reduced unsupported false positives from 22 to 3 and passed 18 of 33 answerable cases for the reranked mode, including 11/13 direct, 3/11 paraphrased and 3/8 compound. It declined more genuine answers than the first candidate. End-to-end latency fell largely because more requests abstained before calling the model, so the lower median does not establish faster answered queries. Reranked retrieval p50/p95 rose to 33.20/64.91 ms; short-circuit generation has 0.01/914.16 ms p50/p95. These are local observations and do not establish production latency.

The latest candidate misses all three release targets: 87.5% unsupported abstention versus 90%, 54.5% answer correctness versus 90%, and 54.5% strict citation correctness versus 95%. The same conservative behavior is retained for local use, with the workflow transition blocked. Domain-dependent lexical rules and a small local extractive model still struggle to identify the requested relation, align paraphrases and complete multi-source requests. Any next model or rules revision should use a fresh independent holdout for release confirmation.

## Final policy-conflict enhancement

The unchanged Gemini and reranked retrieval pipeline passed 8/8 fresh focused cases. The 53-question live quality regression retained 27/28 correct answers and citations and 22/22 correct unsupported abstentions. Applying the final deterministic numerical guard to the same saved responses changed only the two unresolved contradictory replies and produced 3/3 cited clarifications. See the [release report](../docs/GEMINI_RELEASE.md) for the rules, limitations and verification methods.
