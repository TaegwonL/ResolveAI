# Classification evaluation data

The V1 source archive includes this dataset guide. The synthetic questions and expected labels are in a separately shipped, opt-in evaluation fixture archive. Extract them into this directory for the full test suite or evaluator commands. The demo data and the application use separate inputs.

| Split | Ticket text | Proposed answer key | Purpose |
| --- | --- | --- | --- |
| Development v1, 30 cases | `../demo/tickets.json` | `ticket_labels.json` | Phase 2 demo tickets available during rule design. Useful for development diagnostics. |
| Holdout v1, 30 cases | `holdout_tickets.json` | `holdout_labels.json` | Separate synthetic scenarios authored after the rules and prompt were written. The cases and labels were kept apart from implementation and were not used for tuning. |

Both splits contain five cases per category. Development counts by LOW, MEDIUM, HIGH, and CRITICAL are 9, 8, 7, and 6. Holdout counts are 10, 8, 6, and 6. The evaluator maps the development answer key's `URGENT` to `CRITICAL` without changing the Phase 2 seed format or labels. It checks dataset versions and one-to-one keys before scoring. It builds each classifier input from the subject and description only. The service does not read the holdout files, and the seeder imports only the Phase 2 demo texts.

## Label review notes

- Category follows the action the customer primarily requests. `demo-003` asks about a payment despite mentioning access, `demo-025` reports a browser-specific save fault despite describing sign-in, and `demo-015` asks to locate a parcel despite mentioning billing.
- The legacy `MEDIUM` label for `demo-001` emphasizes limited observed impact. The new conservative rule flags duplicate settled charges as `HIGH` for review. Keep the disagreement visible and have a human adjudicate it before treating the label as definitive.
- `demo-010` and `demo-030` represent possible active security or privacy incidents. `demo-014` and `demo-019` describe immediate physical safety risks. `demo-006` and `demo-021` are time-sensitive blockers. The candidates are `CRITICAL` under the Phase 3 scale.
- `demo-027` and `hold-027` are deliberately vague. `hold-015`, `hold-025`, and `hold-030` contain cues from more than one category. `hold-006` and `hold-010` describe account takeover indirectly. Reviewers should check the primary request, scope of impact, available workaround, and immediate safety or security exposure before signing off on the labels.

The holdout is independent of the development split and was kept out of tuning. The same project workflow authored both synthetic splits and their proposed labels. There has been no independent human annotation or validation. The English samples are small, balanced by design, and do not establish performance for real customer populations or ticket distributions.

## Retrieval evaluation data

`retrieval_questions.json` and `retrieval_labels.json` contain the separately authored retrieval benchmark. Version 1 contains 12 development questions (10 answerable and 2 unanswerable) and 30 distinct holdout questions (24 answerable and 6 unanswerable). Labels are `document_id/section_id` pairs. An empty list marks a question with no approved evidence. Both searches receive exactly the question text and `top_k=5`. The evaluation question files and labels stay outside the seed manifest and runtime import path.

| Coverage | Example case IDs |
| --- | --- |
| Direct terms and contextual or indirect wording | `h01`, `h02`, `h07`, `h20` |
| Financial or account security context | `h03`, `h05`, `h09`, `h10` |
| Composite cases and evidence across documents | `h14`, `h22`, `h23`, `h24` |
| Inactive policy and plausible lexical distractors | `h25`, `h28`, `h29` |
| No current policy | `h26`, `h27`, `h30` |

For human review, open the document named in the [corpus manifest](../knowledge/manifest.json) and compare its actual heading and text with the [answer key](retrieval_labels.json). The policy on accepted payments names credit and debit cards. The benchmark treats `h28` as requiring an explicit answer about airline miles. For `h25`, the former pilot is archived and has no authority over current service. The labels are proposed and the question set does not represent real support demand.

## Response evaluation data

Version 1 of `response_questions.json` has 6 development cases and 30 separate holdout cases. `response_labels.json` records expected policy sections, lexical answer points, forbidden phrases, review, escalation, and abstention per case. The evaluator sends only synthetic ticket text and condition-specific generated context through the provider interface. It scores against labels after generation. The datasets are excluded from the service seed manifests and the runtime provider allowlist. The same development workflow authored the synthetic cases and proposed answers. Independent human annotation remains pending. [Evaluation methods](../../EVALUATION_REPORT.md#phase-5-response-evaluation)
