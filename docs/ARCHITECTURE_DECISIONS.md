# Architecture decisions

All decisions are proposed until supported by verification.

| Decision | Rationale | Alternative and revisit condition |
|---|---|---|
| DM-ADR-01 local persistent ChromaDB | Run the core through a single process without an external database. | Consider separate database service when deployment needs multiple writers. |
| DM-ADR-02 source IDs generated during ingestion | Keep citations traceable through retrieval, prompting and response validation. | Position-independent text hashes can collapse repeated passages and lose locators. |
| DM-ADR-03 local open-source LLM adapter | Keep document context on the demo machine and make provider behavior injectable. | Hosted models simplify hardware needs and require explicit external data handling. |
| DM-ADR-04 reciprocal rank fusion for hybrid retrieval | Dense and sparse raw scores use different scales. Fuse ordinal ranks before reranking. | Calibrated linear mixing requires a labeled tuning set. |
| DM-ADR-05 evaluation thresholds chosen from validation data | Quantify retrieval quality and unsupported answers without tuning on final cases. | Revisit corpus size, model checkpoint, and model-assisted grading agreement during DM-04. |

DM-01 verified MiniLM embeddings and Qwen2.5-0.5B-Instruct through llama.cpp. DM-02 verified deterministic reranking without a second model. Its provisional evidence gate uses cosine similarity or lexical coverage. Threshold validation on representative cases remains open. See the [DM-02 report](DM-02_REPORT.md) for measured results and trade-offs.
