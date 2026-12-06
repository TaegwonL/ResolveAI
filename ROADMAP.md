# ResolveAI Roadmap

| Phase | Status | Deliverable |
| --- | --- | --- |
| 1. Foundation | Complete | Python 3.12 environment, project documentation, FastAPI, API liveness, responsive workspace, and automated checks. |
| 2. Inquiry workflow | Complete | SQLite and SQLAlchemy, inquiry intake and queue, status and edit history, summary counts, synthetic fixtures, and API tests. |
| 3. Intelligent classification | Complete | Rule-based and optional LLM ticket analysis, confirmed-label workflow, analysis history, and separate synthetic evaluation. |
| 4. Knowledge Base and retrieval | Complete | Synthetic policies, document processing, ChromaDB indexing, keyword and semantic retrieval, versioned source evidence, and evaluation. |
| 5. Grounded drafts and approval | Feature implementation complete | Versioned evidence-backed drafts, editing and approval, and reproducible local evaluation. Live LLM evaluation is tracked separately. |
| 5.5. Live LLM integration and evaluation | Prepared; blocked on local API credential | Bounded live execution, retained evaluation records, synthetic holdout comparison, and blind review preparation. |
| 6. Workspace redesign | Implemented and locally verified | Responsive SaaS interface, unified evidence-to-approval workflow, reports, two themes, and a synthetic demo. |
| 7. V1 quality assurance and submission preparation | Local QA and rehearsal complete | Reviewed code and dependencies, hardened boundaries, tested the independent workflow safety signal, and prepared submission documentation. |
| 8. V1 release engineering and submission preparation | Release candidate prepared for owner review | Source and optional evaluation archives, portable setup, written submission, screenshot walkthrough and recording plan. Publication and submission are pending owner decisions. |
| V2. Agentic Web expansion | Planned after V1 | Review specification conformance and reuse conditions, then design approved agent interactions and test them. |

## Phase 1 verification

- Confirmed that Conda 26.9.4 resolves the workspace-local `resolveai` environment and runs Python 3.12.16.
- Ran `python -m pytest -q` with 5 passing tests. `python -m pip check` reported no broken requirements.
- Started Uvicorn on `127.0.0.1:8000`. The workspace, health endpoint, both static assets, API reference route, and OpenAPI schema returned HTTP 200. The health JSON matched the documented contract.
- Checked the workspace in the browser with desktop and mobile viewport settings. The panels switched from side by side to stacked without horizontal overflow. Confirmed the status refresh and the response link in the browser.
- Restricted networking blocked dependency downloads and local HTTP checks until the relevant commands ran with network approval. Uvicorn's reload subprocess failed with a Windows named-pipe error in the initial run. The documented single-process command was verified instead.

## Phase 2 verification

- Reused Conda 26.9.4 and Python 3.12.16. SQLite 3.54.1 and SQLAlchemy 2.0.58 were confirmed locally. The restricted package request could not reach PyPI, and installation succeeded with network approval.
- The final run of `python -m pytest -q` passed 37 tests, including the five original tests. `python -m pip check` reported no broken requirements. The suite uses isolated SQLite files and tests rollback for creation, edits, and status changes, as well as concurrent status updates.
- On a separate browser test database, the seed command inserted 30 tickets on its first run and 0 on its second. The browser showed unclassified demo tickets, working inbox pagination, and plain-text rendering of HTML-like ticket input.
- Created a synthetic ticket in the browser, moved it from `OPEN` to `IN_PROGRESS`, and saw both events in its timeline. Counts showed 31 total, 30 open, and 1 in progress. The inbox showed a request error while the server was stopped. After restarting Uvicorn on the same database, the ticket, status, two events, and counts were present again.
- The default development database was left untouched. The browser test used a separate file under the ignored `data/local/` directory.

## Phase 3 verification

- Reused the project Conda environment and existing dependencies. The final regression run passed all 76 tests, including the 37 previous test cases. `pip check` reported no broken requirements.
- Verified a Phase 2 database upgrade with existing ticket and history rows and re-opened it after restart. Tested atomic rollback, concurrent analysis, invalid provider output, timeout and retry handling, and manual label protection on temporary databases.
- On local Uvicorn, registered a synthetic ticket, confirmed a rule-based `Account` and `Critical` result, overrode the confirmed category, and re-ran analysis without changing it. Verified all three analysis records in both timelines after fixing a missing UI refresh. A disabled LLM request returned 503 and displayed the configuration error while retaining the previous result.
- Ran `rules-v1` on 30 development and 30 separate holdout tickets. Holdout category accuracy was 90.00%, priority accuracy was 83.33%, and critical recall was 66.67%. Live LLM mode remains Not Evaluated. [Metrics and limitations](EVALUATION_REPORT.md)
- The holdout missed two indirectly worded account takeover cases by assigning `MEDIUM` instead of `CRITICAL`. The Phase 3 rules and evaluation results remain intact. See the Phase 5 verification for the separate live evaluation status. [Classification failure cases](EVALUATION_REPORT.md)

## Phase 4 verification

- Reused Python 3.12.16 and Conda 26.9.4. Installed ChromaDB 1.5.9 in the existing environment. After owner approval, downloaded the official 83,178,821-byte MiniLM archive, verified the upstream SHA-256, and ran the CPU ONNX encoder locally.
- Registered 13 documents in a separate test corpus, including one inactive fixture. Indexed 12 current documents and 36 chunks. A second CLI run registered 0 new documents and retained the index counts.
- The final run passed 106 tests, including the 76 existing test cases, and `pip check` reported no broken requirements. Tests cover unsafe uploads, current versions, exact sources, partial indexing and repair, persisted search results, and rollback. Mock vectors were used for repeatable storage tests only.
- In the browser, previewed a stored policy, registered and indexed a synthetic TXT document, verified keyword and actual semantic search, and matched an excerpt to the highlighted source section. Retrieved account security evidence for a synthetic ticket, verified its review flag and timeline, and observed Insufficient Evidence for the retired drone policy.
- After stopping and restarting Uvicorn on the same temporary SQLite and Chroma paths, the stored ticket evidence, uploaded document, and 13 active documents with 37 indexed chunks were present. A new local semantic search returned the uploaded source without reindexing. The default development data was left untouched.
- Evaluated both retrieval strategies on the same development and holdout questions. On the 30-question holdout, keyword Recall@5 was 89.58% and semantic Recall@5 was 71.53%. Semantic rejected all six no-answer queries at the tested threshold, while keyword rejected five. [Retrieval metrics and misses](EVALUATION_REPORT.md#phase-4-policy-retrieval-evaluation)

## Phase 5 verification

- Reused Conda 26.9.4, Python 3.12.16, and the existing dependencies. The final suite passed 132 tests, including the 106 earlier tests. `pip check` reported no broken requirements. Coverage includes Phase 4 data migration, restart persistence, transaction rollback, concurrent edits, exact citations, stale evidence, approval guards, and mock provider faults and metering.
- With local Uvicorn and an isolated database, created and analyzed a synthetic return ticket, retrieved policies, viewed the cited excerpt in its source, updated a draft, submitted it, and approved it as Demo Operator. The second revision, approval event, and dashboard count were visible. A ticket with no evidence could not be submitted. A separate account takeover ticket required escalation acknowledgment before approval was available.
- Evaluated 6 development and 30 held-out synthetic cases with both Demo paths and real local semantic embeddings. On holdout, keyword and semantic source coverage were 30/30 and 23/30 expected sections. Correct abstention was 5/5 and 3/5, and the escalation flag matched all 7 labeled escalation cases in both paths. Keyword flagged two complete cases as partial. Semantic missed evidence in several cases. Human claim grounding and unsupported-claim rates remain Not Evaluated. [Detailed metrics](EVALUATION_REPORT.md#phase-5-response-evaluation)
- The project owner approved up to 120 synthetic calls to the pinned OpenAI mini snapshot. The live evaluation preflight stopped because the process had no API key. Zero live requests were made. Both Phase 3 LLM classification and Phase 5 live drafts remain Not Evaluated. Use the approved evaluation and record its results before final V1 submission. [Provider setup and limits](LLM_PROVIDER.md)

## Phase 5.5 verification

- Reused Conda 26.9.4 and Python 3.12.16. Captured a fresh offline run of the rule and both Demo baselines. No prompts, labels, or previous evaluation results were changed.
- Added pre-dispatch cost accounting, a durable attempt ledger, duplicate-run protection, and shuffled blind reviews. All 135 tests passed, `pip check` found no broken requirements, and mock checks exercised budget cutoff, failure handling, usage records, structured response validation, and review export.
- The approved live run again stopped before dispatch because the process had no API key. Actual calls remain 0 and live coverage, latency, security-case outcomes, and usage remain Not Evaluated. The blank human review form is ready. [Evaluation status](EVALUATION_REPORT.md#phase-55-live-llm-evaluation) · [Review form](HUMAN_REVIEW.md)

## Phase 6 verification

- Reused Conda 26.9.4 and Python 3.12.16. Passed 138 tests, including the previous 135, and `pip check` found no broken requirements. The SQLite schema remains v5.
- In the browser, verified Inbox search and filters, page changes and sorting, rule-based ticket analysis, keyword and local semantic retrieval, exact citation preview, draft editing, approval, rejection and revision history. A security case required escalation acknowledgment, and an evidence gap and a stale policy each prevented approval.
- Verified empty workspace states, required-input errors, no-key settings, disconnected-server feedback, and a model-unavailable indexing error. The Windows file picker did not complete under browser automation. Registered a synthetic Markdown fixture through the existing local API and verified its listing, original text, and indexing in the browser. Verified deactivation and reactivation in the browser.
- Checked 1920 × 1080, 1366 × 768, 768px, and 390px layouts. Tested keyboard focus, Escape and focus return, theme persistence, and contrast of the main text, secondary text, links, and warning text in both themes. The seven local screenshots contain synthetic data. [Screens and instructions](UI_GUIDE.md)
- OpenAI usage stayed at zero requests and $0. Phase 5.5 live evaluation and independent assessment of claim grounding remain Not Evaluated.

## Phase 7 verification

- Passed 147 tests, including the previous 138, on Conda 26.9.4 and Python 3.12.16. `pip check` and the JavaScript syntax check passed. Existing migration, persistence, concurrency, and approval tests ran with isolated databases. Line coverage was not measured.
- Rehearsed the three synthetic scenarios in the browser. A server restart preserved three tickets, two approvals, and the MiniLM index. The final asset build showed one search event before the standard approval. Tested literal markup rendering, keyboard source preview, dark-theme persistence, and the 390px layout. Native file-picker upload and named screen-reader narration remain unverified.
- The new synthetic safety set measured 7/8 escalation recall and 7/8 precision with the guard. The original rules achieved 2/8 recall and 2/2 precision on that same set. Existing classification and retrieval benchmarks remained intact. The blinded packet contains 60 unscored Demo outputs. No approved live requests were possible without the missing key. [Evaluation](EVALUATION_REPORT.md#phase-7-account-security-review)
- Queried OSV for 94 installed package/version pairs and identified four unique Chroma advisories affecting standalone server paths. Current demo use remains embedded and local. [Security and public demo decision](SECURITY_REVIEW.md) · [Submission checklist](HACKATHON_CHECKLIST.md) · [Demo script](DEMO_SCRIPT.md)

### Release readiness assessment

| Area | Result | Evidence or outstanding condition |
| --- | --- | --- |
| Core functionality | PASS | The three local scenarios and smoke tests worked. |
| Database integrity | PASS | SQLite v5 migrations, rollbacks, concurrent updates, and restart checks passed. |
| AI classification | PARTIAL | Local rules operate with documented critical misses. The separate guard improves tested escalation and has one miss and one false positive on the new set. |
| Knowledge retrieval | PARTIAL | Both methods work locally. Indirect and compound support questions still miss relevant evidence. |
| Response generation | PARTIAL | Demo drafts and safe fallback work. The known false PARTIAL cases and cloud validation remain open. |
| Citation integrity | PASS | Exact stored excerpts, version checks, and rejection of fabricated or stale citations passed local checks. |
| Human approval | PASS | Required acknowledgments, lifecycle protections, and audit persistence passed. |
| Security | PARTIAL | Strengthened boundaries for the loopback demo. Hosting authentication, rate limits, and verified Chroma server remediation are pending. |
| User interface | PASS | Six screens, consistent state navigation, and desktop and mobile demo flows were verified in scope. |
| Accessibility | PARTIAL | Keyboard, focus return, dark mode, and mobile layout checks passed. Named screen-reader and native picker checks remain open. |
| Reproducibility | PASS | Isolated seeding and restart worked with the existing documented Conda environment. |
| Live LLM evaluation | NOT EVALUATED | Key unavailable. Zero paid calls. |
| Human evaluation | NOT EVALUATED | Packet prepared and unscored. |
| Hackathon compliance | PARTIAL | Official requirements and attribution are documented. Eligibility and entrant declarations and final media require owner review. |
| Public demo readiness | FAIL | No hosted operator access controls. Use the loopback demonstration and recorded or visual walkthrough. |

**Release blockers.** Hosted publication requires approval, isolation, access control, rate limits, and a reviewed dependency disposition. The project still requires a live LLM check before its final V1 submission, separate from Devpost's rules. Entrant eligibility, team declarations, the final video or visual walkthrough, and authorization to submit remain open. A public repository also requires an approved license and source package review.

## Phase 8 release candidate

The owner approved the Phase 7 local demo scope. Phase 8 freezes the V1 feature set and packages the tested application for review. It preserves the evaluation report, supplies separate source and benchmark archives, and adds the screenshot walkthrough and recording plan. The public Devpost requirements were rechecked on December 4, 2026. Registration, eligibility, contributions, publication rights and signed-in form details remain for owner verification.

The existing Conda environment and the fresh PyPI environment each passed 147 tests. The clean environment ran the extracted source and fixture pair. The source-only package started separately, seeded synthetic data, indexed policies locally, and retained a written ticket across two server starts.

Local Demo PASS. Public hosting FAIL. Optional live LLM and independent human evaluation remain Not Evaluated. No provider requests were sent and incurred API cost is US$0. Review the [release index](RELEASE_INDEX.md) for artifacts and [release notes](RELEASE_NOTES.md) for verification. Feature development stops here pending owner review.

## V1.0.0-rc.2 final review changes

The package records version `1.0.0-rc.2` in application settings and the API schema. The verified demonstration now includes a real local MiniLM and ChromaDB search and an evidence-backed Demo template. RC.1 artifacts and prior evaluation results are retained. The approved live benchmark stopped after one unauthenticated HTTP request, leaving all live conditions and independent human scores Not Evaluated. Public hosting remains FAIL. V1 feature development is closed and publication steps await separate owner approval. [RC.2 release index](RELEASE_INDEX.md)

## V1.0.0-rc.3 evaluation closure

The live benchmark completed on the approved synthetic data with two reused classification results, 108 additional requests and zero retries. RC.3 adds version and aggregate display updates, the new evaluation record, and submission material revisions. The release preserves the frozen product workflow and prior packages. Independent review remains open and public hosting remains FAIL. Publication and submission require separate owner decisions. [Evaluation summary](RELEASE_EVALUATION.md#rc3-completed-live-benchmark) · [Release index](RELEASE_INDEX.md)

## V1.0.0-rc.4 final offline review

The RC.3 benchmark and package are preserved. RC.4 keeps the existing specialist review requirement visible to the operator when a draft fails validation, clarifies the duplicate citation and lexical findings, and synchronizes the submission and human review documents. The independent RC.3 environment reported 144/147 passing tests with three ChromaDB environment-dependent failures. The local RC.4 check is reported separately. [Release notes](RELEASE_NOTES.md)

## Hackathon planning

| Version | Hackathon | Target and official deadline |
| --- | --- | --- |
| V1 | [AI OpenBuild](https://ai-openbuild.devpost.com/) | Internal target December 9, 2026. Official deadline December 11, 2026 at 13:45 KST (December 10 at 23:45 EST). |
| V2 | [Open Agentic Web Challenge](https://cognizant-agenticweb.devpost.com/) | Official deadline January 12, 2027 at 01:00 KST (January 11 at 08:00 PST). |

### Official rules reviewed on December 1, 2026

- AI OpenBuild is a student event for eligible individuals at or above the applicable age of majority. Individuals and teams of up to five may enter. AI must play a meaningful role. The rules allow licensed models, APIs, libraries, and datasets and require attribution, disclosure of AI-generated components, and an explanation of work completed during the event. The submission checklist also asks entrants to disclose AI assistance and identify pre-existing components. See the [official rules](https://ai-openbuild.devpost.com/rules) and [submission checklist](https://ai-openbuild.devpost.com/).
- The Open Agentic Web Challenge accepts eligible individuals, teams, and organizations. It calls for a public, specification-conforming website with a public agent network manifest, browser runtime, and an interaction interface. Existing projects that predate the submission period require significant updates during it. The rules require original work and applicable license compliance. The overview describes the project as open source and requires a human explanation in the video. See the [official rules](https://cognizant-agenticweb.devpost.com/rules) and [submission checklist](https://cognizant-agenticweb.devpost.com/).
- The rules reviewed do not explicitly settle submitting a version of the same project to both events or the treatment of AI coding assistance under the V2 originality terms. Keep a record of AI assistance and event-specific contributions. Seek organizer clarification before relying on cross-event reuse or a particular interpretation of the V2 rules. Individual eligibility remains to be confirmed.
