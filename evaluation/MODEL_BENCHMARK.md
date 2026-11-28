# Isolated free-model benchmark

This benchmark tests generation with an identical context, question order, and system instruction for every candidate. It uses 11 synthetic excerpts and 30 predefined questions: 10 direct, five reasoning, five citation-focused, and 10 unsupported. No application components or retrieval are involved. Requests use temperature zero, seed 42, a 128-token output ceiling, and prompt-only JSON. This exposes format failures that a server-enforced schema could mask.

The answer grader accepts predefined normalized short values. Citation credit requires a correct answer and exactly its supporting excerpt IDs, including both sources when needed. Abstention requires the specified JSON status, an empty answer and zero citations. Factual error counts are a proxy for hallucination: valid-JSON answers that assert an incorrect or unsupported fact divided by 30. They include reasoning errors, exclude malformed replies and should be read alongside JSON reliability. Latency is measured client-side from request dispatch to response parsing. Tokens are server-reported and may differ across tokenizers. This is a small synthetic test and the latency is specific to this computer and run.

The weighted score is 30% answer correctness, 30% unsupported abstention, 25% citation correctness, 10% strict JSON reliability, and 5% latency. Latency credit is the fastest completed run's median divided by the model's median. An API error receives zero credit for that trial and removes latency credit for that model. Suitability retains the project targets of 90% answer correctness, 90% unsupported abstention, and 95% citation correctness.

## Cost and availability

All local runs cost $0 in API charges. They have no provider quota and are limited by local hardware. The original Qwen baseline and four publisher-provided GGUF alternatives used Q4_K_M quantization, llama.cpp b12816, six CPU threads, and a 4,096-token context window. The first Qwen3 run exhausted the 128-token cap on reasoning in all 30 cases. The scored Qwen3 run uses LLAMA_ARG_CHAT_TEMPLATE_KWARGS with enable_thinking set to false, retaining the same input and output cap. No hosted calls or billing changes were made.

| Hosted option | Free-tier availability | This run |
|---|---|---|
| Groq GPT-OSS 120B | Listed at 30 RPM, 1,000 RPD, 8,000 TPM and 200,000 TPD | Provider credential unavailable |
| Groq Llama 3.3 70B | Removed from free and developer tiers in August 2026 | Considered and excluded |
| Groq Qwen3.8 27B | Listed at 30 RPM, 1,000 RPD, 8,000 TPM and 200,000 TPD | Provider credential unavailable |
| Gemini 3.1 Flash-Lite | Free standard text input and output on an eligible project. Active quota is project-specific and visible in AI Studio. | Provider credential unavailable |

See [Groq limits](https://console.groq.com/docs/rate-limits), [Groq deprecations](https://console.groq.com/docs/deprecations), [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), and [Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits).

## Reproduce locally

Start llama.cpp with a pinned GGUF and a loopback port. Run one model at a time from the DocuMind root.

```powershell
.venv/Scripts/python.exe evaluation/model_benchmark.py --port 18091 --model MODEL_ALIAS --output .runtime/model-benchmark/MODEL_ALIAS.json
```

| Model | Publisher revision |
|---|---|
| Qwen2.5 0.5B Instruct | [9217f5d](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) |
| Qwen2.5 1.5B Instruct | [91cad51](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9) |
| Granite 3.3 2B Instruct | [7cdf86c](https://huggingface.co/ibm-granite/granite-3.3-2b-instruct-GGUF/tree/7cdf86ccd1f1bb3491c9b7017b033f2e51367397) |
| SmolLM2 1.7B Instruct | [2d4a76a](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF/tree/2d4a76a30b4af41ecd395c35725ac11688d4cfe4) |
| Qwen3 4B | [bc64014](https://huggingface.co/Qwen/Qwen3-4B-GGUF/tree/bc640142c66e1fdd12af0bd68f40445458f3869b) |

## Measured results

| Model | Correct answers /20 | Correct citations /20 | Correct abstentions /10 | Strict JSON /30 | Incorrect factual claims /30 | Latency p50 / p95 (s) | Input / output tokens | Weighted score /100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen3 4B, thinking disabled | 19 | 17 | 6 | 30 | 5 | 3.48 / 4.70 | 16,554 / 770 | 79.58 |
| Granite 3.3 2B Instruct | 11 | 8 | 1 | 21 | 9 | 9.55 / 28.15 | 19,325 / 1,272 | 37.17 |
| Qwen2.5 0.5B Instruct, baseline | 2 | 0 | 0 | 8 | 6 | 2.04 / 7.44 | 16,434 / 601 | 8.80 |
| SmolLM2 1.7B Instruct | 0 | 0 | 0 | 0 | 0 | 1.28 / 6.89 | 17,616 / 1,141 | 5.00 |
| Qwen2.5 1.5B Instruct | 0 | 0 | 0 | 1 | 1 | 6.10 / 10.06 | 16,434 / 873 | 1.38 |

Every scored run completed 30 requests with zero transport errors. Zero counted factual errors for a model that returned no valid JSON indicates no gradable claims. It provides no evidence of factual reliability. Offline capacity is host-bound and has no request quota.

Qwen3 4B led the comparison. Its 95% answer correctness passed the answer target, but 60% unsupported abstention and 85% citation correctness missed the 90% and 95% targets. No tested model qualifies for integration. Hosted scores remain unmeasured because the current shell lacks credentials whose free-tier status can be verified. The prior RAG reliability work and DM-05 remain paused, and TicketTriage remains gated.

## Hosted comparison setup on Windows

1. In [Groq Billing](https://console.groq.com/settings/billing), confirm the selected organization is on the **Free** tier and has no paid billing. Create a key for that organization on the [Groq API keys page](https://console.groq.com/keys).
2. In [Google AI Studio](https://aistudio.google.com/projects), select an eligible project showing **Free tier** with billing disabled. Create a key for that exact project on the [AI Studio API keys page](https://aistudio.google.com/apikey). Check [active rate limits](https://aistudio.google.com/rate-limit) for Gemini 3.1 Flash-Lite before running. Skip Gemini if the model is unavailable or fewer than 30 requests remain.
3. Run these commands in PowerShell from the DocuMind repository. The setup helper asks you to confirm the tier and paste each key into a masked prompt. It uses Windows DPAPI to encrypt each key for the current user and machine and saves it under the Git-ignored runtime directory. Re-run the setup command to replace a key.

```powershell
.\evaluation\hosted_benchmark.ps1 -Target Groq -Configure
.\evaluation\hosted_benchmark.ps1 -Target Gemini -Configure
```

Before running, check that Groq has room for 60 total requests across both models and Google has room for 30. Run these commands serially under the same Windows user. Keys are passed only to the benchmark process. The fixture contains only synthetic excerpts. The runner stops on its first request error or quota rejection and records an incomplete result without retries.

```powershell
.\evaluation\hosted_benchmark.ps1 -Target gpt-oss
.\evaluation\hosted_benchmark.ps1 -Target groq-qwen
.\evaluation\hosted_benchmark.ps1 -Target Gemini
.\.venv\Scripts\python.exe evaluation/hosted_benchmark.py --compare
```

All three runners use the same fixture, instructions, and scoring as the saved Qwen3 4B baseline. They use prompt-only JSON and no tools or search. GPT-OSS 120B uses low reasoning and a 512-token completion cap, Qwen3.8 27B disables reasoning with a 160-token cap, and Gemini 3.1 Flash-Lite uses minimal thinking with a 384-token cap. The runner spaces Groq requests by at least 10 seconds and Gemini requests by at least 15 seconds. Latency excludes deliberate spacing. Token usage includes reported reasoning tokens when the provider exposes them. The comparison recalculates relative latency credit across the completed comparison cohort.

## Gemini 3.1 Flash-Lite result

| Candidate | Answers /20 | Citations /20 | Abstentions /10 | Valid JSON /30 | Incorrect factual claims /30 | Latency p50 / p95 (s) | Input / output tokens | Score /100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gemini 3.1 Flash-Lite | 19 | 19 | 10 | 30 | 1 | 0.69 / 27.87 | 16,700 / 970 | 97.25 |
| Qwen3 4B offline baseline | 19 | 17 | 6 | 30 | 5 | 3.48 / 4.70 | 16,554 / 770 | 78.74 |

Scores use relative latency credit within this two-model comparison. Gemini met all three standalone quality thresholds. Its higher tail latency and two transient HTTP 503 responses matter for integration. On both interruptions, the run resumed at the first unanswered question and preserved completed responses. The completed dataset has 30 graded responses. GPT-OSS 120B and Qwen3.8 27B remain unmeasured until a verified Free-tier Groq key is configured. Integration and the full held-out RAG run remain gated on model selection.
