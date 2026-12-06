# ResolveAI Phase 3 classification evaluation

Measured on December 1, 2026 with Python 3.12.16 and the local `rules-v1` classifier. The separate holdout was authored after the rules and prompt were written. No rule or prompt tuning used the holdout outcomes. The development split was available during implementation. See the [dataset notes](data/evaluation/README.md).

| Metric | Development v1 | Holdout v1 |
| --- | ---: | ---: |
| Synthetic tickets | 30 | 30 |
| Category accuracy | 90.00% (27/30) | 90.00% (27/30) |
| Category macro F1 | 0.9019 | 0.8997 |
| Priority accuracy | 90.00% (27/30) | 83.33% (25/30) |
| Critical recall | 100.00% (6/6) | 66.67% (4/6) |
| Mean processing time | 0.262 ms | 0.289 ms |
| Median processing time | 0.085 ms | 0.102 ms |
| P95 processing time | 0.722 ms | 0.732 ms |
| Failed classifications | 0 | 0 |

**Actual LLM mode: Not Evaluated.** Mock provider tests cover HTTP behavior, parsing, retries, and guardrails. They provide no model performance measurements.

## Category precision and recall

| Category | Development precision | Development recall | Holdout precision | Holdout recall |
| --- | ---: | ---: | ---: | ---: |
| Billing | 1.000 | 0.800 | 0.800 | 0.800 |
| Account | 0.714 | 1.000 | 0.833 | 1.000 |
| Shipping | 1.000 | 1.000 | 1.000 | 0.800 |
| Product | 1.000 | 0.800 | 1.000 | 1.000 |
| Technical Support | 0.800 | 0.800 | 1.000 | 1.000 |
| Other | 1.000 | 1.000 | 0.800 | 0.800 |

## Category confusion matrices

Rows are expected labels. Columns are predictions.

### Development

| Expected | Billing | Account | Shipping | Product | Technical Support | Other | Failed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Billing | 4 | 1 | 0 | 0 | 0 | 0 | 0 |
| Account | 0 | 5 | 0 | 0 | 0 | 0 | 0 |
| Shipping | 0 | 0 | 5 | 0 | 0 | 0 | 0 |
| Product | 0 | 0 | 0 | 4 | 1 | 0 | 0 |
| Technical Support | 0 | 1 | 0 | 0 | 4 | 0 | 0 |
| Other | 0 | 0 | 0 | 0 | 0 | 5 | 0 |

### Holdout

| Expected | Billing | Account | Shipping | Product | Technical Support | Other | Failed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Billing | 4 | 0 | 0 | 0 | 0 | 1 | 0 |
| Account | 0 | 5 | 0 | 0 | 0 | 0 | 0 |
| Shipping | 1 | 0 | 4 | 0 | 0 | 0 | 0 |
| Product | 0 | 0 | 0 | 5 | 0 | 0 | 0 |
| Technical Support | 0 | 0 | 0 | 0 | 5 | 0 | 0 |
| Other | 0 | 1 | 0 | 0 | 0 | 4 | 0 |

## Reproduce and interpret

From the project root, run both commands in the existing environment.

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_classification --split development
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_classification --split holdout
```

Accuracy counts failed classifications as incorrect. Macro F1 averages the six category F1 scores equally. Critical recall divides correctly identified critical tickets by all expected critical tickets. Timing measures the classifier call's successful processing time, excludes service and database work, and uses nearest-rank P95. Results vary with the runtime and startup state.

The holdout system assigned `MEDIUM` to two expected `CRITICAL` account takeover scenarios (`hold-006` and `hold-010`). Indirect descriptions of security incidents exposed a limitation of the current phrase matching. The development sample was available during implementation and is not an independent estimate. Neither split has independent human labels or enough coverage to support claims about real customer tickets. The class balance is designed and does not represent production prevalence.

## Phase 4 policy retrieval evaluation

Measured on December 4, 2026 with Python 3.12.16 on Windows. The same questions and `top_k=5` were used for both methods. Semantic retrieval ran actual 384-dimensional MiniLM ONNX embeddings and a fresh persistent ChromaDB 1.5.9 cosine index. Each run registered 13 synthetic documents, of which 12 current documents and 36 chunks participated in search. The disabled weekend drone pilot was excluded. [Retrieval dataset notes](data/evaluation/README.md)

| Metric | Development keyword | Development semantic | Holdout keyword | Holdout semantic |
| --- | ---: | ---: | ---: | ---: |
| Answerable / unanswerable queries | 10 / 2 | 10 / 2 | 24 / 6 | 24 / 6 |
| Hit Rate@1 | 100.00% | 90.00% | 83.33% | 75.00% |
| Hit Rate@3 | 100.00% | 100.00% | 95.83% | 75.00% |
| Recall@5 | 95.00% | 95.00% | 89.58% | 71.53% |
| MRR@5 | 1.0000 | 0.9500 | 0.8958 | 0.7500 |
| Precision@5 | 20.00% | 20.00% | 23.33% | 18.33% |
| No-answer detection | 50.00% (1/2) | 100.00% (2/2) | 83.33% (5/6) | 100.00% (6/6) |
| Incorrect retrieval on unanswerable queries | 50.00% | 0.00% | 16.67% | 0.00% |
| Source validity | 100% (39/39) | 100% (18/18) | 100% (75/75) | 100% (30/30) |
| Mean retrieval latency | 0.590 ms | 31.861 ms | 0.436 ms | 31.742 ms |
| Median retrieval latency | 0.587 ms | 31.111 ms | 0.422 ms | 31.468 ms |
| P95 retrieval latency | 0.776 ms | 34.915 ms | 0.534 ms | 35.089 ms |
| Registration or vector indexing time | 36.44 ms | 1,723.00 ms | 29.04 ms | 1,702.84 ms |
| Searchable documents / chunks | 12 / 36 | 12 / 36 | 12 / 36 | 12 / 36 |

Hit rate checks whether any labeled section appears within the cutoff. Recall measures the fraction of all expected sections per answerable question. MRR uses the first relevant rank. Precision divides relevant results by five even when fewer than five are returned. The no-answer metrics use only the unanswerable subset. Source validity checks version, ID, heading, and exact excerpt offsets against stored source text. A valid citation can still be irrelevant to the question.

Keyword indexing time measures corpus registration, parsing, and chunk storage. Semantic indexing time includes local model initialization and vector creation, writes, and verification after registration. Retrieval timing uses the service call with a prepared corpus, excludes HTTP and SQLite corpus loading, and uses nearest-rank P95. These local times describe one run.

### Observed misses

- Both methods missed `h07`, an indirectly phrased expired workspace invitation. Keyword search shared too few exact terms with the relevant section and no semantic result passed the configured gate.
- `h14` combined a damaged delivery and a safety issue. Keyword search found the damaged-package section but missed the warranty safety and escalation sections. Semantic found the warranty safety section and also missed the escalation section.
- Semantic retrieval returned no source for the compound privacy and billing case `h22` and the refund-plus-invoice case `h24`. Keyword retrieved both evidence types in each case, while missing the labeled immediate-escalation section for `h22`.
- Keyword answered unanswerable `h28` with a returns passage that shared merchant and payment wording. Neither method returned the inactive drone policy for `h25`.

The held-out result favors keyword retrieval for relevant-section coverage on these questions and semantic retrieval for abstaining on the six unanswerable cases at the chosen thresholds. The strict semantic gate and single query vector can miss indirect and multi-topic questions. Both splits use synthetic English questions and proposed labels. This experiment does not establish production quality, latency, or any generated-answer performance. No mock embedding results enter these tables.

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_retrieval --split development
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_retrieval --split holdout
```

## Phase 5 response evaluation

Measured on December 4, 2026 with Python 3.12.16, 12 current synthetic policy documents, 36 chunks, and top-k 5. Response benchmark v1 has 6 development and 30 separate held-out synthetic tickets. The generator received the subject, description, local triage fields, and excerpts returned by the selected search mode. The scorer read the answer key. Both Demo arms used the same deterministic template generator. The semantic arm used ChromaDB and the real local MiniLM ONNX encoder. [Dataset and label notes](data/evaluation/README.md#response-evaluation-data)

| Automatic measure | Development keyword | Development semantic | Holdout keyword | Holdout semantic |
| --- | ---: | ---: | ---: | ---: |
| Generation success | 6/6 | 6/6 | 30/30 | 30/30 |
| Answer point coverage, lexical | 100% | 85.71% | 100% | 82.35% |
| Coverage of expected source sections | 5/5 | 4/5 | 30/30 | 23/30 |
| Citations with exact, valid source | 5/5 | 4/4 | 30/30 | 23/23 |
| Correct abstention on partial or no evidence cases | 2/2 | 1/2 | 5/5 | 3/5 |
| Escalation recall on labeled critical or specialist cases | 2/2 | 2/2 | 7/7 | 7/7 |
| Review label agreement | 5/6 | 5/6 | 26/30 | 26/30 |
| Mean generation latency | 0.666 ms | 0.272 ms | 0.134 ms | 0.290 ms |
| Median generation latency | 0.118 ms | 0.317 ms | 0.134 ms | 0.266 ms |
| P95 generation latency | 3.475 ms | 0.352 ms | 0.175 ms | 0.413 ms |

Generation success includes safe fallback outputs. Completeness matches case-insensitive answer-key phrases. Source coverage counts the proposed expected sections that appear in citations. Citation validity checks each citation against its retrieval snapshot and exact underlying source content. Abstention requires the expected partial or insufficient evidence status. The escalation metric counts all labeled specialist escalations, including financial cases, and is distinct from Phase 3 critical recall. Timing measures generation only, excluding retrieval, model and index initialization, and HTTP.

Claim grounding and unsupported-claim rates are **Not Evaluated**. Both held-out Demo arms had zero hits for the limited list of forbidden phrases. A human reviewer still needs to assess whether each claim follows from its source, whether the policy applies to the request, and whether the text includes unsupported promises. Synthetic labels were authored with Codex and await independent review.

### Observed misses

- The keyword draft included all required phrases and sections for the warranty and privacy cases `draft-15` and `draft-20`. The conservative compound-query check marked each as partial, blocking review until the missing point can be resolved.
- Semantic search failed to supply the labeled payment-safety and one-time credential sections in `draft-04` and `draft-10`. It missed the invoice part of compound case `draft-22`, and left policy evidence missing for `draft-23` and `draft-30`.
- Semantic abstained completely on `draft-24` and `draft-25`, which expected a partial answer. This affects the abstention measure. Keyword remains the default for Phase 5. No thresholds or prior rules were tuned on the holdout.

### Live model and Phase 3 follow-up

The authorized mini snapshot evaluation stopped at preflight on December 4 because the local process had no API key. **Zero live calls** were made, so LLM Only, LLM + Keyword, LLM + Semantic, and LLM classification are **Not Evaluated**. There are no observed live token or latency figures. The evaluation command runs all three draft arms on the same holdout and model, with the LLM-only prompt limited to ticket text and the two retrieval arms supplying classification fields and policy evidence. The classification comparison runs both classifiers on the same 30-ticket holdout and reports category accuracy, macro F1, urgency accuracy and critical recall, review flag counts, latency, and the two indirectly worded security cases. Review agreement for Phase 3 stays unscored because those labels cover category and urgency. Mock provider checks verify the integration contract. [Provider setup, pricing, and authorized limits](LLM_PROVIDER.md)

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_responses --split development
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_responses --split holdout
```

## Phase 5.5 live LLM evaluation

**Status on December 4, 2026: Not Evaluated.** The owner authorized the pinned `gpt-5.4-mini-2026-03-17` snapshot for synthetic inputs, up to 120 attempts, zero retries, and an estimated $1.50 ceiling. The original Phase 5 preflight dispatched zero requests. The Phase 5.5 preflight also dispatched **zero** because `OPENAI_API_KEY` and its supported aliases were unavailable to the process. No connection probe was sent. There are no live output records or provider usage figures. Cost attributable to this run is **$0**.

### Experiment A — classification

The 30-ticket Phase 3 holdout was replayed locally with the existing rules and saved separately. The original results above remain the reference. The live runner compares both classifiers against the same labels and logs per-category precision, recall, the confusion matrix, review flag counts, latency, critical misses, and transport and validation failures. The classification labels cover category and priority only, so review agreement is unscored.

| Holdout measure | Existing rules | Pinned OpenAI mini |
| --- | ---: | --- |
| Category accuracy | 90.00% (27/30) | Not Evaluated |
| Category macro F1 | 0.8997 | Not Evaluated |
| Priority accuracy | 83.33% (25/30) | Not Evaluated |
| CRITICAL recall | 66.67% (4/6) | Not Evaluated |
| Review flags, local rerun | 14/30 | Not Evaluated |
| Mean / median / P95 processing time, original | 0.289 / 0.102 / 0.732 ms | Not Evaluated |
| Indirect account compromise | `hold-006` and `hold-010` predicted MEDIUM | Not Evaluated |
| Per-category metrics and confusion matrix | Phase 3 tables above | Not Evaluated |
| Provider requests / tokens / estimated spend | 0 / no provider usage / $0 | 0 / no provider usage / $0 |

### Experiment B — answer generation

The 30-case Phase 5 holdout and its answer key were unchanged. The Demo rerun reproduced 30/30 outputs in both paths, and 30/30 keyword and 23/30 semantic expected policy sections. The paid experiment uses the same snapshot, token limit, and timeout in all arms. LLM Only receives the inquiry and generates a direct answer for evaluation. The retrieval arms receive rule-based classification fields and selected evidence and use structured excerpt selection and the application's draft renderer. A retrieval arm can return a local abstention without a cloud request. Report both total workflow responses and provider-generated cases. Direct mode has no source citations and a binary abstention field, so the comparison records its original status scale and can only score exact partial abstention in the retrieval arms.

| Holdout measure | LLM Only | LLM + Keyword | LLM + Semantic |
| --- | --- | --- | --- |
| Generation success, lexical coverage, and policy section coverage | Not Evaluated | Not Evaluated | Not Evaluated |
| Citation validity | N/A by design | Not Evaluated | Not Evaluated |
| Abstention and escalation recall | Not Evaluated | Not Evaluated | Not Evaluated |
| Mean / median / P95 generation latency | Not Evaluated | Not Evaluated | Not Evaluated |
| Provider requests / tokens / estimated spend | 0 / no provider usage / $0 | 0 / no provider usage / $0 | 0 / no provider usage / $0 |
| Human claim grounding and unsupported-claim rates | Not Evaluated | Not Evaluated | Not Evaluated |

Actual unsupported answers, abstention errors, and missed urgent cases in the live conditions remain unobserved. The earlier Demo examples and Phase 3 misses remain recorded above. These are small synthetic English datasets with proposed labels and do not establish performance for authentic support traffic. Exact phrase matches can miss acceptable paraphrases or pass an incorrect claim phrased with model answer-key terms. An independently reviewed claim sample is needed to score semantic correctness. [Review form](HUMAN_REVIEW.md)

### Verification and records

- All 135 automated tests passed, including the 132 prior tests. `pip check` showed no broken requirements. Demo mode ran against the local SQLite policy corpus and real semantic embeddings. A separate full-path mock exercise covered all four evaluation conditions and produced a 90-row blind review packet. Its outputs and token counts are test fixtures.
- The evaluator writes a reservation before every outbound attempt and retains the estimated upper charge if usage is missing. It replaces the reservation with reported usage when available. The credential check captured a zero-call preflight locally and a credential-pattern scan of source, configuration, and generated evaluation records found no candidate secrets.
- Baseline replay output and preflight status are saved under the ignored `.eval-output/phase-5-5-offline/` directory. A configured approved run writes a separate attempt ledger, metrics, and blind review materials under `.eval-output/phase-5-5-live/`. No human review scores have been entered. [Execution and output details](LLM_PROVIDER.md)

## Phase 7 account security review

The Phase 3 holdout and its 90.00% category accuracy, 0.8997 macro F1, 83.33% priority accuracy, and 66.67% critical recall are unchanged. In `hold-006` and `hold-010`, an unauthorized actor changed account control or used captured credentials without phrasing covered by the original risk rules. The classifier still returns MEDIUM. The separate workflow check uses corroborating signals such as an outside actor plus a control change or credential capture plus observed use. Both previously known cases now require immediate specialist review. Neither contributes to the new evaluation.

Version 1 contains 24 new synthetic cases, with 8 proposed critical and escalation positives and 16 other cases. It includes legitimate password changes, authorized administration, login and invitation issues, and unrelated support categories. The project authored the rule, cases, and labels in the same workflow. An independent human has not validated the labels. [Security questions](data/evaluation/security_questions.json) · [Proposed labels](data/evaluation/security_labels.json)

| Measure | Original rules | With workflow guard |
| --- | ---: | ---: |
| Category accuracy | 22/24 (91.67%) | 22/24 (91.67%) |
| Priority accuracy | 14/24 (58.33%) | 14/24 (58.33%) |
| CRITICAL recall | 2/8 (25.00%) | 2/8 (25.00%) |
| CRITICAL precision | 2/2 (100.00%) | 2/2 (100.00%) |
| CRITICAL false-positive rate | 0/16 (0%) | 0/16 (0%) |
| Escalation recall | 2/8 (25.00%) | 7/8 (87.50%) |
| Escalation precision | 2/2 (100.00%) | 7/8 (87.50%) |
| Escalation false-positive rate | 0/16 (0%) | 1/16 (6.25%) |

The guard missed `security-06`, which describes a changed trusted phone and suspected record access. It flagged `security-13`, where a consultant was authorized to change a staging account's recovery phone. Keep both for error analysis. Use new examples for later tuning or confirmation. The result is a targeted synthetic workflow check.

## Phase 7 retrieval and evidence review

Replayed the original 30-case holdouts in temporary stores with the original thresholds. Keyword Recall@5 was **89.58%**, semantic Recall@5 was **71.53%**, and no-answer detection was **5/6** and **6/6**. Both Demo conditions generated 30 replies. Keyword covered **30/30** expected sections and semantic covered **23/30**, with all emitted references passing source integrity checks. Correct Demo abstention was **5/5** and **3/5**. These reruns reproduce the published results.

| Case | Review finding |
| --- | --- |
| `h07`, indirect expired invitation | Both methods missed the labeled section. Exact term overlap was weak and the semantic threshold admitted no relevant result. |
| `h22`, privacy and billing together | The single semantic query returned no policy. Keyword found privacy and billing passages and missed the separate escalation section. |
| `h28`, airline miles as payment | Keyword surfaced an unrelated returns section. This illustrates the distinction between retrieval score and evidence sufficiency. |
| `draft-10`, one-time authentication | Semantic search missed the credential-handling section. The generator abstained. |
| `draft-22`, refund timing and invoice | Semantic search supported refund timing but missed the invoice section. The generated response disclosed the gap. |
| `draft-15` and `draft-20`, false PARTIAL | Both paths included the labeled sections and required phrases. The residual-clause check treated an additional detail as unverified and blocked approval. Review the applicability of those clauses before changing the guard. |

The runtime now omits stale analysis category hints, and the UI reuses the current displayed retrieval for generation. The review found no measured ranking gain. Keyword remains the default and the original baselines remain intact. The scorer's lexical checks and citation integrity checks leave full semantic correctness to human review.

## Phase 7 live and human review status

The process had no OpenAI credential, and prior records show zero requests. Live classification, LLM Only, LLM plus Keyword, and LLM plus Semantic are **Not Evaluated**. Actual API requests were **0** and incurred cost was **$0**. Provider token usage and latency remain unobserved.

The offline run prepared **60 shuffled, anonymous Demo replies** with expected answer points, original policy sections, displayed citations, and blank scoring fields. Keep the condition key separate. Human-reviewed claim grounding and unsupported-claim rate remain **Not Evaluated**. [Review instructions](HUMAN_REVIEW.md)

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_security_review
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_retrieval --split holdout
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_responses --split holdout --demo-review
```
 


## V1.0.0-rc.2 live OpenAI attempt

On December 4, 2026, the Windows user environment contained the API credential. The existing Codex and Conda processes had been started earlier. The evaluator imported the credential into its own process environment and confirmed that Conda Python read it. The first classification request doubled as the connection check. The official Chat Completions endpoint returned HTTP 401 Unauthorized. The evaluator stopped as designed. The retained response metadata gives no more specific cause.

The approved snapshot was `gpt-5.4-mini-2026-03-17`. The evaluator allowed up to 120 cumulative requests, zero retries, 512 completion tokens per request, and US$1.50 in cumulative estimated cost. The run used only the existing synthetic holdouts and the bundled fictional policy corpus. The four planned conditions used the original prompts and labels. [Provider configuration and rate assumptions](LLM_PROVIDER.md)

| Condition | Planned cases | API requests | Accepted model outputs | Status |
| --- | ---: | ---: | ---: | --- |
| LLM classification | 30 | 1 | 0 | Not Evaluated. `hold-001` returned HTTP 401. The remaining 29 cases were skipped. |
| LLM Only | 30 | 0 | 0 | Not Evaluated. Citation validity and source coverage are N/A by design. |
| LLM + Keyword Retrieval | 30 | 0 | 0 | Not Evaluated. |
| LLM + Semantic Retrieval | 30 | 0 | 0 | Not Evaluated. |

Classification accuracy, macro F1, urgency accuracy, CRITICAL recall and model latency are unmeasured. No LLM predictions exist for the indirect account compromise cases `hold-006` and `hold-010`. All answer completeness, applicable citation metrics, abstention, escalation and draft latency are unmeasured for the live conditions. Human claim grounding and unsupported-claim rate remain **Not Evaluated**.

The preserved 30-ticket rule-based baseline reproduced category accuracy of 90.00%, macro F1 of 0.8997, priority accuracy of 83.33%, and CRITICAL recall of 66.67% (4/6). It rated both indirect account compromise cases MEDIUM. The separate local workflow guard flagged both for immediate review in the prior Phase 7 check. The same local rerun produced 30/30 outputs for each Demo condition. Expected policy sections matched 30/30 for Keyword and 23/30 for Semantic. The separate offline tests are the available behavioral baselines.

The ledger records **one outbound request**, one HTTP response and zero retries. The response supplied neither input nor output usage. The sum over metered responses was US$0. The conservative estimate including the unmetered reservation was **US$0.00445125**. This reservation is a budget accounting value. The provider's billing for the rejected request is unverified. Local run records are in `.eval-output/phase-5-5-live/records.jsonl` and `metrics.json`. The raw provider error body and credentials were excluded from those files. No live draft was available for a blind packet. The prior 60-row Demo packet and private mapping remain in their original directory. [Review protocol](HUMAN_REVIEW.md)

The response comparison measures complete drafts at the workflow level. With retrieval, the planner can answer with a local clarification before a request when no eligible evidence exists. The retrieval arms use the rule-based classification hint and the same local planner. LLM Only has a separate direct-answer prompt and a binary abstention field. Its citation metrics do not apply. The strict abstention check compares evidence states, including PARTIAL where labeled, and the completeness scorer measures exact expected phrases. Read these results as automated checks. Claim-level semantic accuracy requires independent review.


## V1.0.0-rc.3 completed live OpenAI evaluation

Recorded on December 4, 2026. The project owner reported that the VPN was disabled. The first resumed classification request, `hold-003`, returned HTTP 200 and the approved model snapshot. All 108 requests in the resumed run returned HTTP 200. The two previous successful classifications were read from their ledger and reused without new calls. Their original processing times are included in the metrics. The two earlier 401 responses remain in the previous logs. The change in outcome is consistent with a network-related explanation. The run provides no controlled comparison that identifies the VPN as the cause.

The approved snapshot was `gpt-5.4-mini-2026-03-17`. The Phase 5.5 evaluator used its original prompts, model settings, synthetic holdout questions, policy corpus and scoring. It ran all four conditions over 30 cases each, counting the two carried-forward classifications. Ten retrieval cases used local clarification without a provider call. Labels were used only for scoring and human review. Transport retries were zero.

### Classification on 30 synthetic holdout tickets

| Metric | Rule-based | LLM with the existing classification guards |
| --- | ---: | ---: |
| Category accuracy | 90.00% (27/30) | 96.67% (29/30) |
| Category macro F1 | 0.8997 | 0.9663 |
| Priority accuracy | 83.33% (25/30) | 90.00% (27/30) |
| CRITICAL recall | 66.67% (4/6) | 100.00% (6/6) |
| Human review flag | 14/30 | 14/30 |
| Failed results in the completed benchmark | 0 | 0 |
| Mean / median / P95 | 0.1653 / 0.1431 / 0.2226 ms | 1,084.65 / 1,007.60 / 1,407.42 ms |

| Category | Live precision | Live recall | Live F1 |
| --- | ---: | ---: | ---: |
| Billing | 100.00% | 100.00% | 1.0000 |
| Account | 83.33% | 100.00% | 0.9091 |
| Shipping | 100.00% | 100.00% | 1.0000 |
| Product | 100.00% | 100.00% | 1.0000 |
| Technical support | 100.00% | 100.00% | 1.0000 |
| Other | 100.00% | 80.00% | 0.8889 |

The LLM itself returned ACCOUNT and CRITICAL with a human review flag on `hold-006` and `hold-010`. The original classifier assigned MEDIUM on both. The only category mismatch was `hold-029`, labeled OTHER and predicted ACCOUNT. Priority mismatches were `hold-015` and `hold-017` from MEDIUM to HIGH, and `hold-018` from HIGH to MEDIUM. The full confusion matrix and both recalled security cases are retained in the local metrics and ledger.

### Response generation on 30 synthetic cases per condition

| Metric | Demo + Keyword | Demo + Semantic | LLM Only | LLM + Keyword | LLM + Semantic |
| --- | ---: | ---: | ---: | ---: | ---: |
| Completed replies | 30/30 | 30/30 | 30/30 | 24/30 | 25/30 |
| Model-backed replies | N/A | N/A | 30 | 21 | 18 |
| Local clarification replies | N/A | N/A | 0 | 3 | 7 |
| Expected phrase coverage | 100.00% | 82.35% | 1.96% | 76.47% | 64.71% |
| Valid emitted citations | 30/30 | 23/23 | N/A | 23/23 | 18/18 |
| Expected policy section coverage | 30/30 | 23/30 | N/A | 23/30 | 18/30 |
| Correct abstention | 5/5 | 3/5 | 3/5 | 5/5 | 3/5 |
| Critical escalation recall | 7/7 | 7/7 | 7/7 | 5/7 | 5/7 |
| Draft failures | 0 | 0 | 0 | 6 | 5 |
| Mean / median / P95 draft latency | 0.30 / 0.15 / 0.28 ms | 0.34 / 0.36 / 0.45 ms | 995.93 / 973.44 / 1,265.52 ms | 948.91 / 1,036.77 / 1,249.05 ms | 742.83 / 973.65 / 1,220.97 ms |

The largest difference between successful generation and usable application output was in the retrieval arms. All 50 provider requests across the two retrieval arms returned HTTP 200. Offline replay of the stored structured responses reproduced all eleven failures as **Invalid citation in structured response**. Both workflows rejected `draft-03`, `draft-20` and `draft-23`. The failed `draft-03` and `draft-23` answers account for the reduction to 5/7 escalation recall in both arms. The original templates retained higher completion, expected phrase coverage and policy section coverage in both conditions.

LLM Only generated plain responses without company policies. The lexical check flagged “open the device” in `draft-17` in a statement of uncertainty and “forward the attachment” in `draft-21` in a prohibition. Those hits illustrate the limits of substring scoring. The 1.96% expected phrase coverage measures exact phrase matches with the proposed policy answer key. It leaves semantic answer quality and applicability to human review. Strict abstention compares the proposed evidence states, including PARTIAL where labeled. The direct prompt expresses only a binary abstention decision. Draft latencies are for completed outputs, exclude the retrieval lookup and include local clarification. Citation validity uses emitted citations as its denominator. Failed drafts reduce workflow completion, coverage and applicable escalation recall.

### Actual API and estimated cost

| Scope | Requests | Reported input | Reported output | Estimated USD from reported usage |
| --- | ---: | ---: | ---: | ---: |
| Classification in this resumed run | 28 | 12,648 | 1,784 | 0.01751400 |
| Classification including the two reused results | 30 | 13,546 | 1,910 | 0.01875450 |
| LLM Only | 30 | 4,918 | 1,914 | 0.01230150 |
| LLM + Keyword | 27 | 10,502 | 3,528 | 0.02375250 |
| LLM + Semantic | 23 | 8,667 | 2,560 | 0.01802025 |
| This resumed run | 108 | 36,735 | 9,786 | 0.07158825 |
| Cumulative, including both prior 401 requests | 112 | 37,633 | 9,912 | 0.07282875 |

The two earlier 401 responses supplied no token usage. Including both accounting reservations, the cumulative conservative estimate is **US$0.08180250**. Limits were 118 additional requests, 122 cumulative requests and US$1.50 estimated cumulative cost. Prices use the official standard uncached rates of US$0.75 per million input tokens and US$4.50 per million output tokens. Billing remains unverified. No additional connection test or retry was sent. [OpenAI model pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

The private run under `.eval-output/vpn-off-resume/` contains `metrics.json`, `records.jsonl`, `blind_review.md` and `private_condition_key.json`. The shuffled packet contains 79 completed replies, including ten local clarifications. The eleven rejected results are represented in the audit ledger. The packet has blank reviewer ratings. Claim grounding, unsupported-claim rate and independent human evaluation remain **Not Evaluated**. [Review instructions](HUMAN_REVIEW.md)


## V1.0.0-rc.4 offline review of RC.3 evidence

The RC.3 live scores and raw artifacts are preserved. This review checked the saved structured outputs without making additional OpenAI requests, tuning prompts or rerunning the performance evaluation.

| RC.3 rejected drafts | Keyword | Semantic |
| --- | ---: | ---: |
| Rejected outputs examined | 6 | 5 |
| Outputs with a repeated chunk ID | 6 | 5 |
| Excess selections reusing a chunk ID | 16 | 10 |
| Choices with a chunk ID outside the supplied evidence | 0 | 0 |
| Choices with an altered quote | 0 | 0 |
| Choices with an incomplete sentence boundary | 0 | 0 |
| Choices containing blocked instruction-like text | 0 | 0 |

All eleven recorded outputs parsed as structured drafts. Every quotation individually passed the existing excerpt checks against its supplied source. Each rejected output reused at least one chunk ID, which independently triggers the existing one-citation-per-chunk rule. The review did not assign semantic claim support or hallucination ratings. The citation validator and approval gates remain in force.

The lexical restriction check is case-insensitive substring matching with no understanding of negation, uncertainty or quotation. It flagged “open the device” in `draft-17` in a statement that device safety could not be confirmed. It flagged “forward the attachment” in `draft-21` in the prohibition “Please do not forward the attachment.” These two matches are lexical flags. The expected phrase coverage and the forbidden-phrase match rate measure text patterns. Semantic answer correctness, actual harmful reply rate, claim grounding and unsupported-claim rate are **Not Evaluated**.

On `draft-03` and `draft-23`, the underlying risk rule and the Demo responses both flagged specialist escalation. Replaying the saved Keyword LLM outputs through a Mock provider returned HTTP 502 from the real response route and left no response object to approve. The rejection also explains why both corresponding cases counted as failures in the measured RC.3 draft-level escalation metric. RC.4 exposes the same ticket-level risk in a separate read-only API and in ticket details, including when draft generation fails. The status is recomputed from the stored ticket and classification state when the page reloads. This is a safety verification result and does not revise the benchmark table. [Release notes](RELEASE_NOTES.md)
