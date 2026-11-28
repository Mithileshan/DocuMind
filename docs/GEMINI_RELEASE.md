# Gemini integration and release verification

Gemini 3.1 Flash-Lite was selected after it passed the 30-question model-only benchmark. Groq candidates were deferred after the console sign-in failed. The provider is opt-in and the offline Qwen3 4B setup remains supported. The benchmark uses synthetic data and no paid services. [Model selection evidence](../evaluation/MODEL_BENCHMARK.md)

## First end-to-end evaluation

The default reranked pipeline was evaluated on 55 fresh synthetic questions prior to changing evidence selection. Recall@3 was 100%, MRR@3 was 0.95, answer and citation correctness were both 12/30, unsupported abstention was 22/22, and unresolved ambiguity abstention was 3/3. All 18 answerable misses were blocked before Gemini was called. The lexical prescreen was too strict for paraphrased, compound and scoped questions.

The Gemini path now passes the top-ranked candidate passages to the model and asks it to check every requested fact, abstain when a fact is missing or ambiguous, and return verbatim quotes with source IDs. The service checks each quote against its indexed chunk and constructs the citation from stored metadata. It displays verified quotes rather than free-form generated claims. This is exact attribution checking. The model still decides semantic relevance, which must be measured separately. The local path retains its deterministic prescreen.

The confirmation fixture was frozen separately before the revised live run. It has 53 questions from 24 new synthetic sources. The release gate requires at least 90% answer correctness, 95% citation correctness and 90% unsupported abstention on that fixture.

## Confirmation result

The independent 53-question fixture passed the numeric quality targets with 27/28 correct answers and citations (96.4%) and 22/22 correct unsupported abstentions (100%). Recall@3 and MRR@3 were both 0.9643. All seven multi-document answers were correct. One paraphrased question missed the required evidence in the top three. The earlier 55-question run used a different fixture, so the figures are separate evaluations.

Gemini selected one policy on all three unresolved ambiguity cases (0/3 correct abstentions). In each case the top two retrieved chunks contained the conflicting policies. This failure is in semantic scope resolution, after successful retrieval. Users should specify the applicable policy variant when more than one exists. Ambiguity remains an open release limitation.

End-to-end latency was 14.98 seconds median and 29.26 seconds p95, including deliberate free-tier request spacing and any provider delays. These timings describe the paced evaluation.

The local regression suite passed 63 tests. Streamlit AppTest against live FastAPI and Gemini verified document upload, a cited answer and an unsupported-question abstention. The dependency consistency check passed. Hosted Docker build and restart verification is tracked by the deployment workflow.

## Deployment verification and interview guide

GitHub Actions verified the locked install, regression suite, container build, runtime upload/query/abstention smoke and Chroma persistence across an API restart. The hosted container smoke uses a controlled provider, and the separate Windows AppTest used live Gemini. [Successful GitHub Actions run](https://github.com/Mithileshan/DocuMind/actions/runs/46091172938)

- Ask how a passage can be retrieved and still be rejected before generation. The initial lexical prescreen excluded all 18 answerable misses. Compare candidate ranks, prescreen output and the final citation before changing retrieval.
- Ask how exact excerpts limit fabricated citations. Gemini returns a source ID and quote. The API verifies a verbatim span, then uses the stored chunk metadata for the locator. This does not verify that the chosen policy matches an unspecified scope.
- Ask how to debug a conflict. Inspect the top passages and their scope. In the three unresolved cases both conflicting policies were retrieved at ranks one and two, so increasing K alone is unlikely to help.
- Ask what deployment evidence is portable. CI verifies the container and persisted index using a controlled transport. The live smoke separately tests the selected hosted service and handles its quota and availability variability.

## Targeted policy-conflict validation

Gemini and the retrieval architecture stayed the same. The query prompt identifies competing values in the retrieved passages. DocuMind verifies the excerpts and resolves precedence only from explicit scope or ordered, effective versions of the same policy and scope. An unresolved conflict returns both excerpts and asks for clarification.

All eight independently authored policy cases passed the final focused live run. They include current and historical supersession, conflicting days with missing metadata, contradictory numeric limits, explicit and omitted scope, and corroboration. The focused fixture is pinned at SHA-256 395d2407eb658b3da3f2843b2adb2789ce59155dbeda21ee01d208572697697f. The code and eight fresh fixtures can be exercised using the free-tier configuration.

```powershell
.\evaluation\hosted_benchmark.ps1 -Target Gemini -PolicyConflicts
```

The final check also detects parallel numerical or coded values that the provider returned as ordinary quotes. The 53-question live regression before this deterministic addition retained 27/28 answers and citations and 22/22 unsupported abstentions. It initially clarified one of three unresolved cases. Replaying the final deterministic check over those exact 53 saved replies changed only the two remaining contradictions and gave 3/3 cited clarifications with the same primary quality counts. The focused validation passed all eight cases, and the local regression suite passed 74 tests.

Policy metadata is read only from available source text. Variants that are expressed through complex paraphrases, omitted from retrieval, or based on undocumented authority can still require human review. This limitation does not prevent a portfolio demonstration with representative documents, but the system should not be treated as an authoritative policy decision engine.

The final code was also rerun live on all three unresolved benchmark cases. Each response requested clarification and cited the two expected conflicting sources.
