# ResolveAI V1 evaluation summary

Recorded on December 4, 2026. The [full evaluation report](EVALUATION_REPORT.md) preserves the original development and holdout results, per-class scores, methods and case analysis. All data below is synthetic.

## RC.4 offline review

All eleven RC.3 retrieval draft failures reused a chunk ID. The offline review inspected every selected quote, including later choices the validator stops before reading. It found zero unknown source IDs, altered quotes, incomplete sentence boundaries, or blocked instruction-like selections in these outputs. Existing citation validation still rejects duplicate chunk IDs. Claim grounding and unsupported-claim rates remain **Not Evaluated**.

The two LLM Only forbidden-phrase flags illustrate the limits of the lexical scorer. The flagged text appeared in an uncertainty statement in `draft-17` and in a prohibition in `draft-21`. Phrase matching and forbidden-phrase hits measure text patterns. Semantic correctness and actual harmful reply rates require independent judgment.

The original RC.3 draft-level escalation recall remains 5/7 for both retrieval arms. In the separate RC.4 safety check, both corresponding urgent tickets retained their specialist warning after a recorded response failed citation validation. [Offline review details](EVALUATION_REPORT.md#v100-rc4-offline-review-of-rc3-evidence) · [Verification](RELEASE_NOTES.md)

## RC.3 completed live benchmark

The resumed run began at `hold-003` and used the two previously successful classifications. All 108 resumed requests returned HTTP 200 with zero retries. The earlier 401 responses remain in the record. The owner reported disabling the VPN, and the change in network conditions alone leaves the cause unconfirmed.

| Measure on the 30 classification tickets | Rule-based | Live LLM |
| --- | ---: | ---: |
| Category accuracy | 90.00% (27/30) | 96.67% (29/30) |
| Macro F1 | 0.8997 | 0.9663 |
| Priority accuracy | 83.33% (25/30) | 90.00% (27/30) |
| CRITICAL recall | 66.67% (4/6) | 100.00% (6/6) |

The LLM classified both indirect compromise cases as ACCOUNT and CRITICAL and requested human review. It miscategorized one OTHER case as ACCOUNT and mismatched three priority labels. Mean classification time was 1,084.65 ms across all 30 valid outputs, including the saved processing times of the two reused cases.

| Measure on 30 draft cases per condition | LLM Only | LLM + Keyword | LLM + Semantic |
| --- | ---: | ---: | ---: |
| Completed replies | 30/30 | 24/30 | 25/30 |
| Expected phrase coverage | 1.96% | 76.47% | 64.71% |
| Valid emitted citations | N/A | 23/23 | 18/18 |
| Expected policy section coverage | N/A | 23/30 | 18/30 |
| Correct abstention | 3/5 | 5/5 | 3/5 |
| Critical escalation recall | 7/7 | 5/7 | 5/7 |
| Local clarifications without a request | 0 | 3 | 7 |

The two retrieval workflows had six and five failed drafts, respectively. Replaying the stored responses offline reproduced the eleven citation validation errors. Two failed cases in each workflow were labeled for escalation. The Demo templates had higher completion and covered more policy sections than the corresponding LLM retrieval workflow on this benchmark. The exact phrase and citation metrics leave semantic correctness and claim support to a reviewer.

The 112 cumulative requests include the two earlier 401 responses. The provider reported 37,633 input and 9,912 output tokens across 110 metered calls, for an estimated **US$0.07282875** at standard uncached rates. The conservative total including both unmetered reservations is **US$0.08180250**. Actual charges remain unverified. The private packet contains 79 completed replies, including ten local clarifications. Independent human review, claim grounding and unsupported-claim rate remain **Not Evaluated**. [Full metrics and methods](EVALUATION_REPORT.md#v100-rc3-completed-live-openai-evaluation) · [Reviewer instructions](HUMAN_REVIEW.md)

## Classification and escalation

| Dataset and measure | Result |
| --- | --- |
| Original 30-ticket classification holdout | Category 27/30 (90.00%), macro F1 0.8997, priority 25/30 (83.33%), CRITICAL recall 4/6 (66.67%). |
| Security set v1, 24 cases, category and priority | Category 22/24 (91.67%) and priority 14/24 (58.33%) with either workflow. |
| Security set, CRITICAL classification | Recall 2/8 (25.00%), precision 2/2 (100.00%) and FPR 0/16 (0%) with either workflow. |
| Security set, escalation recall | Original 2/8 (25.00%). With separate guard 7/8 (87.50%). |
| Security set, escalation precision | Original 2/2 (100.00%). With guard 7/8 (87.50%). |
| Security set, escalation false-positive rate | Original 0/16 (0%). With guard 1/16 (6.25%). |

Two indirect account compromise cases on the original holdout remained MEDIUM and required immediate specialist review under the new guard. They were excluded from the 24-case security comparison. The guard missed a changed trusted phone with suspected record access and flagged an authorized staging account change.

## Retrieval and response drafts

| Measure | Keyword BM25 | Local MiniLM semantic |
| --- | ---: | ---: |
| Recall@5 on 30 retrieval queries | 89.58% | 71.53% |
| No-answer detection on six retrieval queries | 5/6 | 6/6 |
| Source validity on emitted retrieval hits | 75/75 | 30/30 |
| Demo output success on 30 questions per condition | 30/30 | 30/30 |
| Expected source section coverage | 30/30 | 23/30 |
| Emitted draft citation integrity | 30/30 | 23/23 |
| Correct Demo abstention on five designated cases | 5/5 | 3/5 |

The methods both missed an indirectly worded expired-invitation query. Keyword search admitted an unrelated return result for an airline-miles question. Semantic search missed support for the invoice clause in a multi-part ticket. In two Demo cases both paths hit the labeled sections and phrases but flagged a residual clause as unverified and blocked approval. V1 retains Keyword as its default.

The project authored these short English datasets and the guard in the same development process. No independent reviewer has validated the labels. Lexical answer checks and exact source checks leave policy applicability, meaningful completeness and claim grounding to human review. Different corpora, language mixes and business policies could change performance.

## RC.1 verification and evaluation status

- **Software:** 147 automated tests passed. These cover behavior including persistence, request validation and evidence controls. No code-coverage number was measured. [Release verification](RELEASE_NOTES.md)
- **Security:** Local synthetic demo PASS. Public hosting FAIL due to missing production authentication and unresolved dependency findings in the reviewed stack. [Security review](SECURITY_REVIEW.md)
- **Live LLM:** Integration implemented. Classification, LLM Only, LLM plus Keyword and LLM plus Semantic are **Not Evaluated**. API requests 0, incurred API cost US$0. No provider latency, token or quality measurements.
- **Independent human review:** **Not Evaluated**. The 60 shuffled Demo replies have blank ratings. Human claim grounding and unsupported-claim rate stay **Not Evaluated**. [Reviewer instructions](HUMAN_REVIEW.md)

## RC.2 actual API outcome

On December 4, 2026, Conda Python read the API credential from its scoped environment. The first `gpt-5.4-mini-2026-03-17` request, for `hold-001`, returned HTTP 401 Unauthorized. The evaluator stopped immediately with no retries and no accepted outputs. The exact reason for the authentication rejection is unverified.

| Actual run condition | Cases planned | Requests | Valid outputs | Result |
| --- | ---: | ---: | ---: | --- |
| LLM classification | 30 | 1 | 0 | Not Evaluated. No LLM category, urgency or CRITICAL scores. |
| LLM Only | 30 | 0 | 0 | Not Evaluated. Citation validity and source coverage are N/A. |
| LLM + Keyword | 30 | 0 | 0 | Not Evaluated. |
| LLM + Semantic | 30 | 0 | 0 | Not Evaluated. |

The prior rule-based and Demo baselines reproduced. The LLM produced no predictions for the two previously missed indirect security cases. Answer completeness, abstention, escalation and latency comparisons require successful responses. The provider supplied no actual input or output token counts. Reported-usage cost was US$0 across zero metered responses. The unmetered reservation was **US$0.00445125**, and actual billing is unverified. Independent human scoring remains **Not Evaluated**, with no live drafts available for a blind review. [Attempt accounting and comparison method](EVALUATION_REPORT.md#v100-rc2-live-openai-attempt)
