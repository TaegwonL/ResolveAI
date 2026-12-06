# Phase 7 code and security review

Reviewed on December 4, 2026. All application checks used ResolveAI-owned local fixtures, synthetic tickets, and isolated SQLite and Chroma paths. The application is an unauthenticated loopback demo. The release decision applies separately to local rehearsal and hosted use.

## Review scope

| Area | Checked behavior |
| --- | --- |
| Architecture and maintainability | FastAPI routes validate inputs and use separate storage, classifier, retrieval, and response components. The browser continues to consume the same API contracts. The shared per-ticket operation guard replaces the classification-only implementation. |
| Transactions and migrations | SQLite uses foreign keys, immediate write transactions, version checks, and a unique approved-response constraint. Existing schema upgrades and injected rollback tests passed. A loopback restart preserved approved responses, and local semantic search used the persisted index. |
| Concurrent and repeated work | Analysis and drafting reserve a ticket per operation before provider work. Approvals and edits still check optimistic versions in SQLite. The guards are scoped to one process. |
| Boundary and error handling | API body size is bounded before JSON parsing. Request validation avoids returning raw inputs. Database failures now log an error class only. Existing query, upload, path, and version validations remain in place. |
| Browser state and resource use | The selected ticket and saved search remain coordinated across panels. A saved search is reused when its method matches the draft request, with fresh search when required. One redundant settings load was removed. Chroma closes on shutdown and the local model initializes on demand. |
| Dependencies and coverage | Verified the installed inventory against OSV, checked dependency consistency and JavaScript syntax, and ran the full suite. This review did not measure line coverage or conduct load testing. |

## App findings and fixes

| Severity | File and location | Observed boundary and impact | Fix and verification |
| --- | --- | --- | --- |
| High | `app/classification_api.py`, `classify_ticket` | With optional cloud configuration, custom ticket text could reach the provider. The draft API already checked bundled data. The old route had no equivalent classification check. | Both live app routes now require unchanged bundled synthetic tickets before outbound work. A mock that fails if called verified that arbitrary and edited seeded tickets are rejected and blocked draft requests create no retrieval. |
| Medium | `app/main.py`, API request boundary | Non-upload API writes lacked a pre-parse request-wide cap. Field limits applied only after the full input was parsed. | Cap API writes at 512 KiB before routing, including streamed bodies. The documented 64 KiB document limit is unchanged. Declared and streamed over-limit tests returned 413 and wrote no rows. |
| Medium | `app/main.py`, `database_error` | Logging an SQL exception with its traceback also recorded the underlying driver message. A driver or trigger can include submitted text in that message. | Log only the exception class. A synthetic driver sentinel stayed absent from response and logs and the failed write rolled back. The documented Uvicorn command also disables access logs because its default access log includes query strings. |
| Medium | `app/response_api.py`, create and regenerate | A second generation on the same ticket could reach the provider before either request checked the final version. This could use duplicate quota and create avoidable searches. | Reserve create and regenerate together before provider or retrieval work. The concurrency test held one fake completion open and observed a single provider invocation, one saved response, and one 409. |
| Medium | `app/llm_provider.py`, structured output | The credential guard originally inspected only the serialized string. A valid JSON string can encode the characters differently and decode to the same credential. | Check decoded strings and keys as well. The synthetic encoded-marker test rejected the output without logging the marker. Configuration rejects a model name containing the configured key. |
| Low | `app/knowledge_api.py`, `retrieve_ticket` | A stale analysis still supplied a category tie-break after ticket text changed. | Use the latest classification hint only for the current text revision while keeping the prior conservative review signal. The regression observes the hint before and after an edit. |
| Low | `app/static/knowledge.js`, `app/static/responses.js`, workspace startup | Draft creation re-ran the same search the operator had just viewed. A retrieval hit could also be mistaken for sufficient evidence. Phase 7 initially showed stale browser module assets after a restart. | Reuse the visible, current retrieval snapshot for the same method. Label search hits as candidates, remove a duplicate settings load, and version updated JavaScript asset URLs. The repeated browser rehearsal recorded one retrieval event, one generated draft, and a valid approval. |

## Defensive verification

- Input and display. The browser rendered a synthetic HTML-formatted subject literally with no corresponding HTML element. Browser rendering paths use text nodes, with a same-origin content security policy on the workspace. Existing upload tests cover type, paths, controls, byte limits, and inert Markdown. A literal query regression checks quotes and SQL wildcard characters as data. SQLAlchemy binds values instead of assembling user text into statements.
- Policy and approval. Existing regressions cover ticket and policy prompt injection, invented or altered citations, source versions, stale data, insufficient evidence, and failed edits and approvals. A new API regression checks state fields in an edit, approval before review, and response IDs from another ticket. Mandatory source and applicable escalation acknowledgment were verified in the browser.
- Provider and disclosure. Mock tests cover invalid structured outputs, bounded attempts and retries, timeouts, and secret redaction. Settings returns readiness without a key. Synthetic answer keys stay outside the static directory, and the blind condition key stays outside the runtime and outside the reviewer packet. No paid requests were made.

## Dependency findings

OSV matched **eight records** for installed `chromadb==1.5.9` across **94 PyPI package/version pairs**. The records resolve to four unique CVEs. Two involve code execution in Chroma's HTTP service and two involve cross-tenant authorization. No fixed published PyPI release was verified during this review. The current ResolveAI path uses an embedded, single-process `PersistentClient` with no embedding function configured on the collection and a fixed local ONNX encoder. The app starts no standalone Chroma HTTP service and takes no remote model repository from users. The advisories remain an open blocker for exposing an affected server configuration. [OSV query documentation](https://google.github.io/osv.dev/post-v1-querybatch/) · [Published Chroma package](https://pypi.org/project/chromadb/)

| Unique advisory | Upstream severity | ResolveAI disposition |
| --- | --- | --- |
| [CVE-2026-45829](https://osv.dev/vulnerability/GHSA-f4j7-r4q5-qw2c) | Critical | Exclude Chroma HTTP service from the demo. Confirm a patched release before authorizing that service. |
| [CVE-2026-45833](https://osv.dev/vulnerability/GHSA-36p7-vc44-83pf) | Critical | Same deployment restriction. Keep collection and model configuration operator-owned. |
| [CVE-2026-45830](https://osv.dev/vulnerability/GHSA-2wm9-hf6c-p5cr) | High | Keep demo storage isolated and avoid standalone tenant access. |
| [CVE-2026-45831](https://osv.dev/vulnerability/GHSA-xph7-9rjv-w5fr) | High | Same deployment restriction. Verify tenant authorization before any multi-tenant hosting. |

The scan covered recognized PyPI distributions in the environment. It did not evaluate native dependency inventories, model artifacts for vulnerabilities, or whether an upstream advisory is exploitable in this app.

## Public demo decision

| Option | What judges receive | Status |
| --- | --- | --- |
| A. Local demo and recorded walkthrough | Show the three verified paths and visible limitations with fictional policies. Share screenshots and a short video or visual walkthrough. | Recommended. Rehearsal passed. Final video or walkthrough selection is pending. |
| B. Public reproducible repository | Give judges local setup instructions, fixture credit, and packaged source. Exclude environment files, databases, logs, weights, private review materials, and evaluation answer keys from the public artifact. | Optional, pending owner approval and a release license and content review. Include published aggregates only. |
| C. Isolated hosted demo | Give judges temporary scoped access to disposable synthetic state, with administrative routes gated. | Blocked for this release configuration. |

For a future hosted demo, use synthetic inputs only and a separate database and vector directory. Leave external LLM access disabled. Enforce authentication or a restricted demo operator session, endpoint-specific rate and concurrency limits, request size limits, secret-free client responses, and no public answer keys. Gate upload, status changes, and indexing as administrative operations. An operator-controlled reset can rotate a disposable snapshot between sessions without touching development data. Show a prominent demo notice. Review applicable advisories, logging, and rollback before approving deployment.

## Phase 7 change inventory

- Application. `main.py`, `request_limits.py`, `ticket_service.py`, `classification_api.py`, `response_api.py`, `response_generation.py`, `knowledge_api.py`, `llm_provider.py`, and `security_review.py` under `app/`.
- Browser. `index.html`, `tickets.js`, `workspace.js`, `knowledge.js`, and `responses.js` under `app/static/`.
- QA and evaluation. `tests/test_phase7_security.py`, `scripts/evaluate_security_review.py`, `scripts/evaluate_responses.py`, `scripts/live_evaluation.py`, and the separate security questions and answer key under `data/evaluation/`.
- Documentation. README, roadmap, project specification, AI usage notes, evaluation report, human review instructions, provider notes, UI guide, this security review, submission checklist, third-party notices, and demo script.

## Phase 8 release review

Local synthetic demo **PASS**. Public application or Chroma HTTP hosting **FAIL**. The release preserves the embedded configuration and existing dependency pins. See the Phase 7 advisory inventory above for the review date and scope.

The project folder had no Git repository and no Git history or remote to audit. The release uses an audited local source ZIP. Local initialization is deferred to the owner-approved publication workflow. The source ZIP is allowlisted, and the optional evaluation fixtures are stored in a separate archive. FastAPI serves the `app/static/` directory. Evaluation questions and labels live outside that directory and have no serving route. The dashboard displays published aggregates.

Credential variables were checked for presence without printing values. The local live request ledger was absent and prior records document zero requests. Audit checks cover archive paths, configuration placeholders, common credential formats, machine-specific paths, personal-data indicators, file size and excluded runtime state. Automated matching and a review of selected media leave the owner's final rights and publication review open. [Release index](RELEASE_INDEX.md)

## RC.2 release review

Public hosting remains **FAIL** under the Phase 7 and Phase 8 findings. The RC.2 browser rehearsal used synthetic data with the provider disabled. It reconfirmed that source acknowledgment gates approval, escalated cases need separate confirmation, and insufficient evidence blocks review. The approved synthetic live evaluator recorded one HTTP 401 result and stopped. The ledger retained response status and usage fields with no credential or raw provider error message. [RC.2 evaluation](RELEASE_EVALUATION.md#rc2-actual-api-outcome)
