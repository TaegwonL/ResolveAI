# AI Assistance Disclosure

## Scope of assistance

The project owner defined ResolveAI's product goals, stack, interface direction, data restrictions, and phase requirements. The owner approved Phases 1–5 before authorizing their successors. OpenAI Codex assisted with implementation and verification.

| Phase | Codex assistance |
| --- | --- |
| 1 | Checked the local Conda environment, authored the project documentation and starter FastAPI workspace, implemented the health route, wrote and ran automated tests, and verified the workspace in the browser. |
| 2 | Designed and implemented the ticket schema, request validation, transaction handling, ticket APIs, and browser integration. Drafted the 30 synthetic tickets and separate proposed labels. Wrote and ran the API, database, and seed tests, verified the ticket workflow and restart persistence in the browser, and updated project documentation. |
| 3 | Implemented the rule-based classifier, LLM transport and guarded prompt, classification persistence and its migration, operator confirmation and history UI, and the metrics script. Authored a separate synthetic holdout and proposed labels after the classifier and prompt were written. Ran rule-based evaluations, automated mock provider tests, and the local browser workflow. |
| 4 | Implemented document processing, persistent local vector indexing, keyword and actual local semantic retrieval, cited evidence, and browser integration. Authored fictional policies and separate retrieval questions and proposed labels. Ran the retrieval benchmark and verified browser and automated workflows. The project owner approved the public model download. |
| 5 | Implemented evidence-based templates and optional structured model output, exact citation checks, the response review workflow, schema migration, and dashboard integration. Authored the separate synthetic response benchmark and proposed labels. Ran local keyword and semantic evaluations, mock provider tests, and the browser workflow. Reviewed official provider model, pricing, and data-handling references. |
| 5.5 | Added evaluation request accounting and local artifact export, authored a blind review form, and verified structure and accounting with a mock provider. Reproduced the local holdout baselines and checked credential presence without reading a key into the report. |
| 6 | Redesigned and implemented the static workspace, theme controls, navigation, dashboard analytics, policy browsing, and the ticket-to-approval flow. Added aggregate endpoint tests and captured browser screenshots using synthetic data. Verified both search modes and approval safeguards locally. |
| 7 | Used Codex in ChatGPT to review the source, implement regression fixes and the separate safety guard, author a new synthetic security dataset and proposed labels, run local browser and automated tests, review official rules and dependencies, and draft the submission checklist and demo script. Codex also generated a blind review packet. An independent human has not scored it. |

The in-event ResolveAI work is the phase-specific implementation and verification listed above. The existing Conda and editor setup, external Python packages, model architecture and weights, and OpenAI service are third-party or pre-existing components. The owner should confirm the individual contribution timeline and use of AI assistance when entering team information. [Third-party notices](THIRD_PARTY_NOTICES.md) · [Submission checklist](HACKATHON_CHECKLIST.md)

All seed and evaluation cases are fictional. The implemented LLM transport was tested with a mock provider. The owner authorized a bounded synthetic API evaluation. Its credential preflight stopped before any live call. The performance report identifies the limits of the synthetic labels and automated checks. [Evaluation report](EVALUATION_REPORT.md)

## Human review before submission

- Review the implementation and the documented test results. Verify the demonstrated workflow and describe the project owner's contributions accurately.
- Review the synthetic tickets and adjudicate ambiguous category and urgency labels before publishing evaluation results.
- Review the synthetic policies and retrieval judgments, including multi-document and no-answer cases, before submitting retrieval claims.
- Independently review the response benchmark labels and sample outputs, and annotate claim grounding and unsupported claims. Confirm live model behavior with the approved synthetic evaluation before the V1 submission.
- Verify package licenses and credit third-party components, AI assistance, and work completed during each event. Confirm organizer expectations for cross-event reuse and AI coding assistance before relying on either.
- Review the submission text, public materials, and any accounts or deployment involved. The local development workspace has no authentication.

## Release preparation

For Phase 8, Codex reviewed the project and public event rules, helped prepare technical and Devpost materials, rehearsed the synthetic workflow, captured actual screens, and assembled and verified local release archives. The Phase 8 verification used no live provider requests and generated no human review scores.

The project owner reports using ChatGPT to help plan the project, formulate development instructions, design evaluations, and review the source packages independently. The owner set the scope, approved development phases and paid evaluation limits, and provided the independent review findings used to scope RC.2. Codex implemented and verified the targeted changes and prepared the updated evidence and release archives. Confirm the detailed human contribution timeline before submission. Release, licensing and publication decisions remain with the project owner. [RC.2 evaluation](RELEASE_EVALUATION.md)

For RC.3, the owner authorized the bounded live evaluation and reported changing the network state. Codex reused two saved classification results, executed the unchanged benchmark prompts on the approved synthetic data, audited requests, tokens and estimated cost, replayed citation failures locally, and prepared the aggregate publication materials and blinded review packet. GPT-5.4 mini supplied classification and draft outputs for the live benchmark. Independent human scores have not been assigned. [RC.3 evaluation](RELEASE_EVALUATION.md#rc3-completed-live-benchmark)

## References

- Transaction and foreign-key behavior informed the SQLite integration. [SQLAlchemy SQLite documentation](https://docs.sqlalchemy.org/en/20/dialects/sqlite.html)
- Schema changes and the optional structured-output adapter used official references. [SQLite ALTER TABLE](https://www.sqlite.org/lang_altertable.html) · [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- Phase 4 uses the published Apache 2.0 MiniLM model and Chroma's ONNX implementation. [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [Chroma ONNX packaging](https://github.com/chroma-core/onnx-embedding)
- The event asks entrants to disclose AI assistance and identify pre-existing work. [AI OpenBuild submission requirements](https://ai-openbuild.devpost.com/) · [AI OpenBuild official rules](https://ai-openbuild.devpost.com/rules)
