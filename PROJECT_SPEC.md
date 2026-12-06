# ResolveAI Product and Architecture Specification

## Product goal

ResolveAI is a customer support workspace for teams that triage inquiries, search internal policies, draft evidence-backed replies, and approve responses. Support specialists review replies, while support managers track the team's work and outcomes.

## V1 requirements

| Capability | Acceptance criteria |
| --- | --- |
| Inquiry intake and management | Operators can register an inquiry, view a queue, open the details, and update its status. |
| AI classification | A recorded category suggestion is shown with the inquiry and can be corrected by an operator. |
| Urgency assessment | A recorded urgency suggestion and rationale are visible and can be overridden. |
| Internal policy search | An operator can search the indexed corpus and open matching document sections. |
| RAG reply drafts | The draft service retrieves relevant passages, uses them to draft a reply, and flags insufficient evidence for review. |
| Evidence and citations | Grounded claims reference identifiable documents and passages the reviewer can inspect. |
| Editing and approval | An operator can edit the draft and explicitly approve it. Approval records the final text. |
| Manager dashboard | Views show support KPIs computed from stored inquiries and events. |
| Processing history and statistics | Inquiry history records status changes and the times of triage, drafting, edits, and approval. Dashboard counts can be traced to persisted records. |
| Evaluation | Run a repeatable evaluation over labeled synthetic tickets and policies. Report observed classification, urgency, retrieval, citation, and latency results with the dataset size and methodology. |

The primary flow is intake, triage, policy retrieval, draft with citations, human edit and approval, then history and reporting. Enterprise production use requires a separate review of authentication, authorization, tenant isolation, data retention, and operational security.

## Interface

- English UI with a navy sidebar, a white content area, blue accents, and responsive layouts.
- Use visible focus indicators, meaningful button text, and textual status indicators.
- Phase 1 presents a workspace overview, live API status, and working links to developer resources.
- Phase 2 adds database-backed counts, the Support Inbox, ticket creation, ticket details, status changes, and a timeline to the same workspace.
- Phase 3 adds ticket analysis, model identity, analysis history, and explicit label confirmation in the ticket detail view.
- Phase 4 adds policy registration, indexing and search, versioned source previews, and saved evidence on ticket details.
- Phase 5 adds a response workspace inside ticket details with draft generation, source previews, editing, review, rejection, approval, revision history, and stored dashboard response counts.
- Phase 6 separates Overview, Support Inbox, AI Assistant, Knowledge Base, Analytics, and Settings. The selected ticket stays in context while navigating. The Assistant places ticket context, policy evidence, and response review side by side on wide screens and stacks panels on mobile.

## Architecture

Use one FastAPI application with Uvicorn on Python 3.12. Serve HTML, CSS, JavaScript, and JSON from the same origin. Keep API routes below `/api`, static assets below `/static`, and the page at `/`. Application startup initializes SQLite. The liveness request performs no database query or provider call.

The application entry point is `app/main.py`. The browser code is in `app/static/` and the automated tests are in `tests/`. Add these boundaries alongside the features that use them.

| Boundary | Responsibility |
| --- | --- |
| API routes | Validate inputs and return HTTP responses for inquiries, drafts, and reporting. |
| Workflow services | Coordinate triage, retrieval, drafting, approval, and status transitions. |
| SQLAlchemy and SQLite | Persist inquiries, document metadata, draft revisions, approvals, and history. Record state transitions and their events in the same transaction. |
| RAG and ChromaDB | Index policy chunks with stable document and section IDs. Retrieve passages and return references alongside evidence. |
| Model provider | Implement classification, urgency, and draft generation behind a replaceable application interface. |
| Tests and evaluations | Verify API and workflow behavior with pytest, and measure AI behavior against a versioned synthetic dataset. |

## Demo Mode

The workspace runs without credentials. Phase 2 offers an optional seed command for 30 synthetic English inquiries. Seeded rows are tagged as demo data and start with category and priority unset. The seeder reads the runtime dataset. The server reads the persisted rows. The separately versioned evaluation file joins by synthetic key and records category and urgency labels. Demo Mode uses synthetic policies, deterministic triage, local retrieval, and evidence-based draft templates. Demo and LLM-backed modes return the same response shape and identify their generation method. Configure and use a paid model provider only with the project owner's approval.

## Phase 2 database

| SQLite table | Columns and constraints |
| --- | --- |
| `tickets` | Integer primary key `id`. Required `subject` (1–160 characters) and `description` (1–5,000 characters). Nullable checked enums `category` and `priority`. Required checked enum `status`. UTC `created_at` and `updated_at`. Nullable unique `demo_key` reserved for seed records. |
| `ticket_history` | Integer primary key `id`. Required `ticket_id` foreign key to `tickets.id` with restricted deletion. Required checked `action`, optional `old_value` JSON object, required `new_value` JSON object, required `actor`, and UTC `created_at`. |

Ticket indexes cover category, priority, status, and `(created_at, id)`. The timeline index covers `(ticket_id, created_at, id)`. The server enables SQLite foreign keys on every connection. API timestamps use UTC RFC 3339 strings. The server assigns `local-operator` for API writes and `demo-seed` for seeded creation events.

Ticket creation and its `CREATED` event commit together. Edits append `UPDATED` with previous and new field values, and unchanged edits skip the event. A valid status change and its `STATUS_CHANGED` event commit together. SQLite write transactions acquire the write lock before reading the current status so concurrent requests validate against the latest committed state. Ticket and history deletion are outside Phase 2 scope.

All tickets start in `OPEN`. The API exposes the available transitions on returned tickets. Repeating a status or requesting a transition outside the table returns HTTP 409.

| Current status | Allowed next statuses |
| --- | --- |
| `OPEN` | `IN_PROGRESS`, `CLOSED` |
| `IN_PROGRESS` | `OPEN`, `PENDING_REVIEW` |
| `PENDING_REVIEW` | `IN_PROGRESS`, `RESOLVED` |
| `RESOLVED` | `IN_PROGRESS`, `CLOSED` |
| `CLOSED` | None |

### Evaluation labels

The dataset contains five cases per category, with short, ambiguous, and multi-topic requests among longer scenarios. The category follows the primary requested action. `LOW` covers informational or deferrable requests. `MEDIUM` covers an issue with limited impact and no immediate deadline. `HIGH` covers an approaching deadline or substantial disruption with a workaround. `URGENT` covers an active critical blocker, safety issue, or security incident. A human reviewer should adjudicate ambiguous labels before using them for reported scores.

## Phase 1 acceptance

- The `resolveai` Conda environment runs Python 3.12.
- `GET /` serves the ResolveAI workspace in an English UI at `http://127.0.0.1:8000`.
- `GET /api/health` responds with HTTP 200 and `{"status":"ok","service":"resolveai"}`.
- The UI, API, and static assets work without API keys or third-party services.
- Automated tests and loopback HTTP checks have recorded results.

## Phase 2 acceptance

- A fresh local database initializes on startup and ticket data survives restart.
- Create, list, read, edit, status, history, and dashboard APIs validate their inputs and persist the requested changes.
- The workspace can create and read tickets, change status, show the timeline, and display stored counts.
- The seed command loads 30 marked synthetic tickets once per database, and evaluation labels stay in their own file.
- Automated tests use temporary SQLite files, and dependency and browser verification results are recorded in `ROADMAP.md`.

## Phase 3 classification

Both classifier implementations accept only the ticket subject and description. The local classifier applies English patterns and deterministic category scoring, with review for ambiguous, mixed, high-risk, or instruction-like input. Sentiment is assessed separately from priority. A replaceable LLM provider can return the same typed fields. Only explicitly enabled, configured LLM requests can use the HTTP provider. The application validates the model response, enforces local review and escalation rules for recognized risks, and surfaces failures to the caller.

Every run records a category, priority, sentiment, brief public rationale, review flag, suggested action, method, provider, model, measured processing time, and UTC timestamp. Classification priorities are `LOW`, `MEDIUM`, `HIGH`, and `CRITICAL`. The existing `tickets.priority` and API retain `URGENT`, so applying `CRITICAL` maps to `URGENT`. This avoids changing existing ticket values, clients, and query filters. Sentiment can be `POSITIVE`, `NEUTRAL`, `NEGATIVE`, or `MIXED`.

`ticket_classifications` stores the full typed results, a ticket foreign key, and a content revision based on the most recent title or description edit. Analysis and its `CLASSIFIED` timeline event commit together. Schema version 3 creates the analysis table and migrates the Phase 2 timeline constraint while preserving existing ticket and history rows. The application checks for intervening edits before committing predictions or applying them. An in-progress analysis for the same ticket is rejected in the local server, and the write transaction also rejects results based on a superseded run.

Analysis leaves confirmed labels and ticket status intact. The apply API fills missing labels by default. Explicit overrides require the operator's expected current labels and are rejected if they changed. The newest prediction for the current content can be applied. The ticket status workflow remains operator-controlled. Risk suggestions are advisory and the workflow has no customer message-sending capability.

Evaluation separates the development and holdout splits from runtime. No real production inference has been measured. See the [local evaluation report](EVALUATION_REPORT.md).

## Phase 4 knowledge base and evidence

The bundled corpus is twelve current English policies for fictional Harbor Finch Commerce and one inactive fixture. A UTF-8 Markdown or TXT upload supplies its document ID, title, category, numeric version, effective date, and status. The parser preserves headings and exact source offsets, strips a BOM, and normalizes newlines. Chunking stays within section boundaries, uses 720 characters and 120 overlap by default, and preserves stable content-based IDs. Source and chunk fingerprints use SHA-256. Duplicate content and non-increasing versions are rejected.

| SQLite table | Responsibility |
| --- | --- |
| `knowledge_documents` | Versioned source, metadata, sections, SHA-256, and index readiness. Document ID plus version identifies a unique revision. |
| `knowledge_chunks` | Source offsets, exact excerpts, stable IDs, section headings, and fingerprints linked to document revisions. |
| `ticket_retrievals` | Saved evidence, method, scores and timings, ticket and corpus revisions, review requirement, and UTC creation time. |

Schema version 4 preserves the previous data and extends the timeline constraint to accept `RETRIEVED`. Ticket snapshots and `RETRIEVED` events are atomic. ChromaDB keeps separate persistent search vectors and chunk metadata. SQLite is authoritative for sources and current eligibility. The latest version whose effective date has arrived governs retrieval. If that version is inactive, earlier versions remain archived. A future revision can be indexed without becoming eligible early.

Keyword retrieval uses BM25 over the approved candidates. Semantic retrieval uses local ONNX embeddings and asks ChromaDB to rank only eligible chunk IDs. Both support a document filter, a category filter, and a bounded top-k. A ticket's confirmed or suggested category is used for tie-breaking when the operator has not explicitly filtered. Evidence links identify the actual stored document version and section. Unsupported results return Insufficient Evidence. Corpus and ticket revisions flag stale snapshots, and relevant safety and human review requirements carry forward.

An index is marked complete after readback verifies all expected vector IDs and metadata. A partial or inconsistent index gives a recoverable error, and reindexing upserts canonical records without resetting the store. Uploaded documents are displayed literally. The local encoder does not run its downloader. Runtime retrieval performs no model API call. The evaluation uses independent synthetic development and holdout questions and the actual local model. [Retrieval evaluation](EVALUATION_REPORT.md#phase-4-policy-retrieval-evaluation)

## Phase 5 response workspace

Generation starts with the current ticket and the most recent analysis for its content. It validates an explicitly selected retrieval snapshot or runs a fresh search. Keyword is the default, and Semantic is selectable. Demo generation renders matching policy passages and their citation numbers into a deterministic template. The optional structured-output adapter selects excerpts from the same bounded context. The server validates its Pydantic output and renders canonical source paragraphs with their qualifications. Provider errors leave the generation attempt failed and preserve existing drafts.

Each cited chunk must belong to the exact saved retrieval. Its document ID, title, version, section, source offsets, and excerpt must match the current SQLite policy. The response exposes citation validity, evidence coverage (`SUFFICIENT`, `PARTIAL`, or `INSUFFICIENT`), claim grounding, and the review decision independently. Coverage uses conservative literal checks, including on compound requests. Missing points and limitations remain visible. Claim grounding stays `UNVERIFIED` because it requires a reader to check all claims. Only sufficient, current evidence can enter review for approval. Safe fallback language indicates that more information or specialist review is needed.

The response can inherit review and escalation requirements for financial, privacy, security, and urgent issues. Approval requires the local operator to confirm that the latest text matches the sources and to acknowledge specialist escalation separately when required. Response actions leave the ticket status under the operator's control. The workflow stores local approvals and has no customer delivery integration.

| SQLite table | Responsibility |
| --- | --- |
| `ticket_responses` | Ticket, classification and retrieval references, response status, current revision, optimistic lock version, UTC timestamps, and review actor and note. A partial unique index permits one approved response per ticket. |
| `response_revisions` | Append-only text, evidence and citation snapshots, selected method, provider and model, elapsed time, optional provider token counts, author, and UTC creation time. Each revision number is unique within its response. |

Schema version 5 adds response tables and migrates the ticket history constraint. The generation, edit, submission, approval, rejection, and supersession events commit with their corresponding state changes. Edits require the current version and create a new revision. Editing pending review returns the response to draft. Approving a replacement marks the previous approval superseded in the same transaction. Regenerating creates a separate candidate. A changed ticket or active policy corpus blocks review and approval until fresh evidence is obtained.

The Cloud LLM drafting path accepts unchanged bundled synthetic tickets and canonical active demo policy excerpts. The transport uses strict JSON schema, bounded inputs and completion tokens, a timeout, bounded retries and attempts, and disabled application storage on the provider request. Ticket and policy text are untrusted data. Local guardrails do not provide a general guarantee against unsupported claims or prompt injection. The service remains a local demo with a `Demo Operator` label and no authentication. [Provider configuration and costs](LLM_PROVIDER.md) · [Evaluation and limitations](EVALUATION_REPORT.md#phase-5-response-evaluation)

## Phase 6 workspace

The application uses the existing static HTML, CSS, and JavaScript with locally served icons. The theme defaults to the operating system setting and stores explicit overrides in browser storage. URLs use page fragments for navigation. The current ticket is stored per browser session, and applied filters remain in the Inbox view when opening the Assistant.

`GET /api/workspace/dashboard` aggregates SQLite tickets, responses, recent timeline events, and recorded timing samples. High priority counts active tickets with confirmed High or Urgent priority. Awaiting review counts distinct tickets in review or with a pending response. Active policies use the same current-version rules as retrieval. The Analytics view distinguishes those operational metrics from a static aggregate snapshot of the published synthetic holdouts. The answer keys are kept outside the static directory.

`GET /api/workspace/settings` reports app version, defaults, provider readiness, credential presence, and a safe configured model identifier, while knowledge and health use their existing read endpoints. Live evaluation status stays Not Evaluated. The settings page has no credential entry field.

Workflow badges depend on saved classification, retrieval, and response state. Stale records show Refresh required. The Assistant uses the existing approval endpoints and renders the server's blockers, source validity, evidence coverage, and escalation requirement. A document version's content timestamp is its registration timestamp because the stored text is immutable. Index status is shown separately. [Workspace walkthrough](UI_GUIDE.md)

## Phase 7 release safeguards

API writes have a 512 KiB transport cap and narrower existing field limits. Database error logs omit driver payloads. App-initiated cloud analysis and generation require unchanged bundled synthetic tickets, and cloud drafts additionally require bundled sources. A per-ticket operation reservation limits repeating provider work in one process. SQLite version and transaction checks continue to protect persisted state.

A separate security workflow check requests immediate specialist review for corroborating signs of unexpected account control or credential misuse while preserving predicted category and urgency. Current displayed retrieval can be reused for drafts. Stale classification cannot supply a new category hint. The application remains a loopback demo. [Security review](SECURITY_REVIEW.md) · [Evaluation report](EVALUATION_REPORT.md#phase-7-account-security-review)

## V1 release candidate

The V1 feature set is frozen. The release package targets reproducible local use on Windows with synthetic tickets and policies and an optional local model. Ship the source apart from evaluation questions and labels. The submission materials use a visual walkthrough or a locally recorded demo. Publication and official submission require owner approval. [Release index](RELEASE_INDEX.md)
