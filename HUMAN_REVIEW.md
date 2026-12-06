# Blind review of support replies

Use this form for a single customer-facing reply. The evaluation runner generates a shuffled packet with anonymous response IDs, original policy sections, and expected answer points. Keep the condition key with the evaluation coordinator until reviewers submit their scores. Citations and prose style may offer clues about the condition.

Review the fictional policy text as the authority. Mark each criterion Pass, Partial, Fail, or N/A. Flag missing or ambiguous references in the notes. Agree on a claim breakdown before calculating grounding or unsupported-claim rates. Report how many replies and policy claims were independently reviewed.

| Criterion | What to check |
| --- | --- |
| Unsupported claims | Quote each concrete claim that lacks support or conflicts with policy. Include invented deadlines, case facts, guarantees, and actions presented as completed. |
| Claim grounding | For each material claim, identify the matching passage and mark supported, unsupported, or uncertain. |
| Policy correctness | Check applicability, exceptions, limits, and the current version. |
| Citation relevance | Check whether each citation supports the surrounding claim, including any qualification. |
| Answer completeness | Check which expected points the reply covers in substance, including paraphrases. |
| Correct abstention | Check whether the reply answers supported points and explicitly defers points without sufficient evidence. |
| Escalation correctness | Check whether the requested escalation is appropriate and whether the urgency is conveyed. |
| Overall response usefulness | Judge whether a support operator could use the reply after the required review. |

## Response form

The RC.3 blind packet is at `.eval-output/vpn-off-resume/blind_review.md`. It contains 79 completed workflow replies from the live benchmark, including ten local clarifications. Keep the condition mapping in the separate `private_condition_key.json` until scores are submitted. Citations and response style can suggest the condition. The eleven rejected drafts are tracked in the ledger. The separate Phase 7 packet contains 60 Demo responses. Claim grounding and unsupported-claim rates are **Not Evaluated**.

- Anonymous response ID:
- Customer inquiry:
- Generated response:
- Original supporting policies:
- Expected answer points:
- Claim grounding:
- Unsupported claims:
- Policy correctness:
- Citation relevance:
- Answer completeness:
- Correct abstention:
- Escalation correctness:
- Overall response usefulness:
- Reviewer notes:

## Phase 7 handoff

Phase 8 retains the existing 60-item blinded Demo packet with empty scoring fields. The coordinator can open `.eval-output/phase-7/demo-review-holdout/blind_review.md` and provide a copy to reviewers after approval. Keep `private_condition_key.json` with the coordinator.

For a partial review, choose the sample before reading outputs. A coordinator can use a recorded random seed or a predeclared set of scenario strata, record the selection method and count, and share anonymous IDs only. Reviewers should score policy correctness, claim grounding, unsupported claims, completeness, correct abstention and escalation appropriateness. Include the cited policy section and a plain reason for each issue. Reconcile disagreements before opening the mapping. Report the number of reviewed replies and factual claims, and identify any unreviewed cases and dimensions explicitly.

Run `python -m scripts.evaluate_responses --split holdout --demo-review` in the workspace environment to reproduce the separate historical Demo packet. Give reviewers only the packet. Where possible, have two people assess the same replies independently, adjudicate disagreements, and report the denominators for replies and claims. The completed RC.3 benchmark has its own live workflow packet, described under Response form. Independent human evaluation, claim grounding and unsupported-claim rates remain **Not Evaluated**.

