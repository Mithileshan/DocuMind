# RAG reliability

## Why the previous gate admitted unsupported answers

The original query path accepted chunk-level cosine similarity of at least 0.5 or lexical coverage of at least 0.5. Generation then checked whether the quoted text existed in the selected chunk. This allowed a faithful quotation about the same topic to stand in for the specific requested fact.

| Question | Best chunk | Cosine | Lexical coverage | Reranked score | Missing evidence |
|---|---|---:|---:|---:|---|
| Actual numeric value of the guest Wi-Fi code | `visitors.txt` | 0.4637 | 0.7273 | 0.6132 | The passage says reception provides a code and never gives its value. |
| Refresh time of the weekly planning dashboard | `planning-access.txt` | 0.4656 | 0.6000 | 0.5695 | The passage describes the dashboard and its access form. It gives no refresh time. |

The old model quoted a meeting-room directions sentence for the code question and a dashboard description for the refresh question. Both quotes resolved to real source text. The failure was answer relevance.

## Evidence and answer validation

1. Rank chunks using the selected retrieval mode, then inspect source spans for topical anchors and any question-specific requirements. Catalogued identifiers and explicit scope qualifiers must match. Typed questions require an actual value in the span, such as a date, charge, count, code, color or time. A schedule question with a named action also requires that action. Comparable candidates with incompatible values abstain when the query leaves their scope unresolved.
2. Send only qualified spans to the model. If any required question part lacks evidence, abstain before contacting the model.
3. Resolve the model's passage ID and compare its normalized quote with the exact source span. Typed questions require a value present in that quote. Other questions require information beyond restating the question anchors. Return one-based locators from the original chunk.
4. For explicit compound questions and recognized paired scopes, retrieve separate evidence for each part. Return distinct validated quotes and citations only when all parts have support.

Simple questions make at most one generation call. Compound questions make at most one per qualified part. The policy adds neither a model nor an embedding call for a simple question. Shorter prompts can reduce generation work, and compound cases can take longer because their calls run sequentially.

## Development verification

The independent development set contains three answerable cases, three unsupported cases and one unresolved ambiguity. Dense, hybrid and reranked modes each answered and cited all three supported cases, including the two-document case, and abstained on all four cases without a resolved answer. The full regression suite passed 52 tests, including no-provider abstention, an exact quote that omits the requested quantity, a missing predicate, ambiguity and compound citation coverage.

The source-span policy uses English token normalization and a bounded set of answer patterns. It can abstain when a correct answer uses unfamiliar wording, require more context across chunk boundaries, or admit a relevant-looking candidate when a question has implicit conditions. It provides auditable rejection rules and has no general semantic entailment guarantee. Development outcomes guide implementation. The separate held-out evaluation determines whether the acceptance thresholds are met.

## Bounded follow-up

The first independent run of the reranked candidate achieved 12/24 unsupported abstentions and 24/33 strict answer-and-citation successes. Common errors involved a sourced passage that answered a different attribute of the right topic and a compound response that supplied only one requested fact.

The second candidate checks explicit request fields and actions, adds typed quantity, size, frequency, contact and responsible-party values, and requires stronger topical agreement for yes/no questions. It can distribute a list of requested fields over a shared subject. It abstains before retrieval for a question with more than four recognized parts. This keeps per-query work bounded and prevents a partial answer from appearing complete.

The follow-up passed 55 regression tests. Its new focused tests use independent examples involving a warranty, an upload-size limit, ownership of a camera approval and a studio's contact details. Source selection still uses English patterns and token matching. An alias, implicit predicate, nested compound or cross-sentence relationship outside those patterns can lower recall. The independent evaluator measures the trade-off.
