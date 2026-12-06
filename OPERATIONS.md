# ResolveAI API and operations reference

Start with the [Windows quick start](README.md#quick-start-on-windows). The commands below use its Conda variables. Attach the separate evaluation fixture archive for evaluation reruns.

## Ticket API

| Method and route | Behavior |
| --- | --- |
| `POST /api/tickets` | Create an `OPEN` ticket from `subject` and `description`. Returns 201 and the ticket. |
| `GET /api/tickets` | List tickets with `items`, `page`, `page_size`, and filtered `total`. |
| `GET /api/tickets/{ticket_id}` | Return a ticket and its allowed next statuses. |
| `PATCH /api/tickets/{ticket_id}` | Update `subject`, `description`, `category`, or `priority`. Pass `null` to clear category or priority. |
| `PATCH /api/tickets/{ticket_id}/status` | Change status with `{"status":"IN_PROGRESS"}` and append the history event. |
| `GET /api/tickets/{ticket_id}/history` | Return `ticket_id` and timeline `items`, earliest first. |
| `GET /api/dashboard/summary` | Return `total`, `demo_total`, and `by_status` counts from SQLite. |

List options are `page` (default 1, maximum 1,000,000), `page_size` (1–100, default 10), `q` (literal case-insensitive text in English subjects or descriptions, up to 200 characters), `category`, `priority`, `status`, and `sort` (`desc` by default or `asc`). Sort uses creation time and ticket ID to break ties. For example, use `/api/tickets?q=invoice&status=OPEN&sort=asc`. Category codes are `BILLING`, `ACCOUNT`, `SHIPPING`, `PRODUCT`, `TECHNICAL_SUPPORT`, and `OTHER`. Priority codes are `LOW`, `MEDIUM`, `HIGH`, and `URGENT`.

Error bodies have a `detail` string. Validation errors return HTTP 422 and include `issues`. Missing tickets return HTTP 404, invalid transitions return HTTP 409, and database lock timeouts return HTTP 503. The transition rules are in [PROJECT_SPEC.md](PROJECT_SPEC.md).

## Ticket classification

Open a ticket and select **Analyze Ticket**. **Rule-based (Demo)** is the default and uses the local classifier. The result shows predictions, sentiment, a short rationale, review advice, method, and processing time. Use **Apply classification** to confirm or change the suggested labels. **Analysis history** lists previous runs. An analysis never changes the ticket's status. Existing confirmed labels stay in place unless explicitly overridden.

| Method and route | Behavior |
| --- | --- |
| `POST /api/tickets/{ticket_id}/classify` | Returns 201 and stores a new run. Omit the body or send `{"method":"RULE_BASED"}` for Demo Mode. Use `{"method":"LLM"}` only for a configured, approved session. |
| `GET /api/tickets/{ticket_id}/classification` | Returns the latest prediction and `is_stale`. Returns 404 if no analysis exists. |
| `GET /api/tickets/{ticket_id}/classification/history` | Returns runs newest first with `items`, `page`, `page_size`, and `total`. |
| `POST /api/tickets/{ticket_id}/classification/{analysis_id}/apply` | Applies the latest prediction for the current text. An empty body fills missing labels. Send `category` and/or `priority` with `expected: {category, priority}` for explicit overrides. `expected` uses the current ticket values, including `URGENT` or `null`. Overrides use classification codes, including `CRITICAL`. |

Analysis priorities are `LOW`, `MEDIUM`, `HIGH`, and `CRITICAL`. Applying a `CRITICAL` prediction writes the existing `URGENT` ticket value, preserving compatibility with Phase 2 clients. Classification changes appear in the ticket timeline. Stale results, duplicate in-flight requests, and conflicts with newer results or confirmed labels return 409.

### Optional LLM and offline testing

The default configuration keeps outbound LLM calls disabled. After approval for real provider use, set `RESOLVEAI_LLM_ENABLED=true`, `RESOLVEAI_LLM_MODEL` to a model supporting strict Chat Completions JSON schema, and `RESOLVEAI_LLM_API_KEY` through the local environment. `RESOLVEAI_LLM_BASE_URL` is optional and defaults to `https://api.openai.com/v1`. `.env.example` shows placeholder names. The app reads the process environment. [Structured model output reference](https://developers.openai.com/api/docs/guides/structured-outputs)

Disabled or incomplete LLM settings return 503. Invalid or failed provider responses return 502 and a provider timeout returns 504. The application may retry a transient failure. The approved evaluation uses zero retries. LLM errors are returned to the caller without a local-classifier substitution. Mock tests verify the interface, and live results are tracked separately. [Phase 5.5 evaluation](EVALUATION_REPORT.md#phase-55-live-llm-evaluation)

### Updating an earlier database

Stop the local service before upgrading. If you have an existing SQLite file, make a local backup with the service stopped. Startup upgrades to schema version 5 in a transaction. It retains existing tickets, timelines, classifications, and retrieval data and creates the response and revision tables. It is safe to run startup again. To roll back to an earlier application version, restore its pre-upgrade backup.

## Evaluate the classifier

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_classification --split development
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_classification --split holdout
```

Both commands use the local classifier. The optional `--method llm` uses the same scoring with an approved provider. See the [evaluation report](EVALUATION_REPORT.md) and [dataset notes](data/evaluation/README.md) for the recorded results, split definitions, and limitations.

## Knowledge Base

Run the seed command to load the Harbor Finch Commerce policy set. Stop the server before using the CLI to change its vector store. Run the CLI and server with the same database and vector path settings. Repeating either seed command preserves stored versions and reviews. [Policy directory](data/knowledge/README.md)

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.seed_knowledge
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.seed_knowledge --index
```

The first command makes keyword search available from SQLite. The second command also prepares the semantic index when the model files are installed. In the workspace, **Knowledge Base** lists policies, version and index status, and the number of chunks. Use **Upload document**, then optionally **Index** to prepare its vectors. Search results link to the exact stored section. In ticket details, **Find Relevant Policies** searches the subject and description, saves evidence, and appends a history event.

### Local model preparation

Semantic search uses Chroma's CPU ONNX export of `sentence-transformers/all-MiniLM-L6-v2`. The English model emits 384-dimensional vectors. It is available under Apache 2.0, fits the demo corpus, and runs on the existing Windows Python 3.12 environment without PyTorch. The downloaded archive measured 83,178,821 bytes. Keep it under the ignored `data/local/models/all-MiniLM-L6-v2` directory. [Model card and license](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [Official archive and hash pin](https://github.com/chroma-core/chroma/blob/main/chromadb/utils/embedding_functions/onnx_mini_lm_l6_v2.py)

Download the archive separately before preparing the local model. Place the official `onnx.tar.gz` there and run the preparation command. It verifies SHA-256 and extracts only the six expected files. The server never downloads the model and does not send queries or documents to an embedding endpoint. The project owner approved this download during Phase 4. [Official model archive](https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz)

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.prepare_embeddings
```

### Knowledge API

| Method and route | Purpose |
| --- | --- |
| `GET /api/knowledge/documents` | List registered versions, current eligibility, and index status. |
| `GET /api/knowledge/documents/{document_id}` | Preview stored sections. Pass `?version=` to open an exact version. |
| `POST /api/knowledge/documents` | Register a UTF-8 Markdown or plain-text file. Returns 201. |
| `POST /api/knowledge/documents/{document_id}/index` | Verify or repair the semantic index. Supports `?version=`. |
| `PATCH /api/knowledge/documents/{document_id}/status` | Set `ACTIVE` or `INACTIVE` on a version. |
| `POST /api/knowledge/search` | Search current policy versions. |
| `GET /api/knowledge/status` | Read model and store availability, counts, and out-of-sync document IDs. |
| `POST /api/tickets/{ticket_id}/retrieve` | Search and save evidence from a ticket. Returns 201. |
| `GET /api/tickets/{ticket_id}/retrieval` | Read the latest saved result and staleness flag. |
| `GET /api/tickets/{ticket_id}/retrieval/history` | Read earlier saved runs, newest first. Supports `?page=` with 20 results per page. |

Send uploads as JSON with `document_id`, `title`, `category`, `effective_date`, `filename`, and `content`. The defaults are version `1` and status `ACTIVE`. Use a simple `.md` or `.txt` filename and at most 64 KiB of UTF-8 content. Markdown headings or `[Section heading]` lines define sections. Plain text without headings is stored under Overview. File content is never executed or used as a server path. A later revision has a higher numeric version and distinct content. Use the status route to retire a version.

Search accepts `query`, `method` (`KEYWORD` or `SEMANTIC`), `top_k` (1–20, default 5), and optional `category` or `document_id` filters. Ticket retrieval uses the same options with the query derived from the ticket. The response includes rank, version, section and chunk identity, a literal excerpt, raw score, and elapsed time. Keyword BM25 scores rank higher when larger. Chroma distance ranks closer when smaller. The defaults are a BM25 threshold of 1.6 (scaled for corpora smaller than three chunks), and cosine similarity of 0.48. These are search gates. They do not express probability or confidence. `insufficient_evidence` means no candidate passed the gate.

### Storage and recovery

SQLite owns the source, metadata, chunks, and ticket evidence. Chroma's default folder is the SQLite path plus `.vectors`. `RESOLVEAI_CHROMA_PATH` and `RESOLVEAI_MODEL_DIR` can point to a different local directory. Configure the size and overlap with `RESOLVEAI_CHUNK_SIZE` and `RESOLVEAI_CHUNK_OVERLAP`. The defaults of 720 and 120 characters retain context across long section boundaries and usually fit the MiniLM context for concise English prose. Existing chunks remain linked to their registered version. Use a new corpus workspace to test a different chunk configuration end to end.

The semantic index uses stable chunk IDs. If `/api/knowledge/status` reports an out-of-sync document, run its Index/Reindex action again or run `python -m scripts.seed_knowledge --index` with the server stopped. It validates the canonical metadata and rewrites missing or damaged entries. Archived vectors stay excluded from current search. Keyword search remains available when the local model or vector store is unavailable. The embedded store is intended for a single local Uvicorn worker. Back up the SQLite database and vector directory with the service stopped before changing storage settings.

Run the same retrieval evaluation against both search methods on isolated databases.

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_retrieval --split development
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_retrieval --split holdout
```

The report records real local model results and known misses. Mock embeddings in the tests exercise the storage interfaces. [Retrieval evaluation](EVALUATION_REPORT.md#phase-4-policy-retrieval-evaluation)

## Draft and review a response

1. From the project directory, run `& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.seed_knowledge` to load the bundled policies. Use the Knowledge Base controls or the seed command with `--index` when using Semantic retrieval with the prepared local model.
2. Create a synthetic ticket or open a demo ticket. Run **Analyze Ticket** and **Find Relevant Policies** to inspect its evidence. In the response workspace, choose **Demo template** and generate a draft. Keyword is the default. Generation can perform its own current search.
3. Open **View Sources** to read the original version, policy section, and cited excerpt. Compare every claim with the provided excerpts and check the unanswered points. Claim grounding stays **Unverified** in the automatic checks.
4. Edit and save the draft if needed. Submit it for review when evidence is sufficient. Confirm that the latest claims match the sources and acknowledge escalation when requested. Approve or reject the response and inspect its revision and ticket history. The dashboard reads response counts from SQLite.

Regenerate creates a separate candidate. Approved responses become superseded only after the replacement is approved. Editing text while it is pending review returns it to draft. Partial, insufficient, or stale evidence prevents approval, and a policy or ticket edit requires a fresh draft and review. The local actor is labeled Demo Operator. Approval records the response locally.

### Response API

The first nine routes are relative to `/api/tickets/{ticket_id}/responses`. State writes and regeneration use the response's `expected_version` where applicable. A conflict returns HTTP 409.

| Method | Path | Action |
| --- | --- | --- |
| POST | base path | Generate from a fresh search or a current `retrieval_id` |
| GET | base path | List responses for the ticket |
| GET | `/{response_id}` | Fetch the current revision and review blockers |
| PATCH | `/{response_id}` | Edit text and append a revision |
| POST | `/{response_id}/regenerate` | Create a separate draft from current evidence |
| POST | `/{response_id}/review` | Submit the current revision |
| POST | `/{response_id}/approve` | Approve with explicit source and applicable escalation confirmations |
| POST | `/{response_id}/reject` | Record a rejection and its reason |
| GET | `/{response_id}/history` | Read revisions and workflow events |
| GET | `/api/dashboard/responses` | Read persisted total, pending review, and approved counts |

The optional **Configured LLM** drafting mode uses the same workflow and requires an approved provider configuration and unchanged bundled synthetic input and evidence. The service validates structured provider output and citations before saving drafts. Provider failures are returned to the caller. [Provider setup, costs, and limits](LLM_PROVIDER.md)

### Workspace tour

Use **Overview** for stored queue summaries, **Support Inbox** to find tickets, and **AI Assistant** to move from analysis to evidence and review. **Knowledge Base** manages policy versions and local indexing. **Analytics** shows operational metrics and published synthetic evaluations in separate sections. **Settings** shows runtime readiness and the theme preference. The published live benchmark is independent of the current application's provider configuration. [Isolated demo instructions and screenshots](UI_GUIDE.md)

### Evaluate response generation

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_responses --split development
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_responses --split holdout
```

The evaluator uses a scratch SQLite database and vector store. Semantic results require the prepared local model. Expected outcomes live in a separate label file. [Response evaluation](EVALUATION_REPORT.md#phase-5-response-evaluation)

### Approved live evaluation and human review

Run the separately approved synthetic holdout evaluation with the pinned model and a local `OPENAI_API_KEY`. The first classification request is the connection check. Limits are 120 attempts, zero retries, and an estimated $1.50 ceiling. Follow the settings in the provider guide. [Provider configuration](LLM_PROVIDER.md)

The evaluator reserves and records each outbound attempt before dispatch. Its one-run output directory `.eval-output/phase-5-5-live/` contains `records.jsonl` and `metrics.json`. When draft outputs exist, it also creates `blind_review.md` and a separate `private_condition_key.json`. Give reviewers only the blind packet and keep the key with the evaluation coordinator. The local directory is ignored by Git. [Blank review form](HUMAN_REVIEW.md)

## Project layout

```text
app/
  main.py          FastAPI app factory, workspace, and liveness
  database.py      SQLite connections, schema setup, and transactions
  models.py        Ticket, policy, response, and history models
  schemas.py       API input and response models
  classifiers.py   Local and provider-backed classifiers
  classification_api.py  Analysis persistence and confirmation routes
  knowledge_api.py  Document and ticket evidence routes
  knowledge_documents.py  Document processing and revision rules
  knowledge_vectors.py  Offline embeddings and persistent ChromaDB
  retrieval.py     Keyword and semantic search strategies
  response_api.py  Draft, approval, revision, and summary endpoints
  response_generation.py  Evidence selection, validation, and response generators
  response_schemas.py  Draft, citation, and review schemas
  workspace_api.py  Dashboard aggregation and redacted runtime settings
  llm_provider.py  Optional structured-output transport
  tickets.py       Ticket and dashboard API routes
  ticket_service.py  Shared ticket and history writes
  static/          Workspace HTML, CSS, and browser code
data/
  demo/            Synthetic ticket content
  knowledge/       Fictional policy corpus and manifest
  evaluation/      Separate classification, retrieval, and response benchmarks
scripts/
  seed_demo.py     Repeatable synthetic data loader
  evaluate_classification.py  Offline and opt-in LLM benchmark
  seed_knowledge.py  Policy registration and optional vector indexing
  prepare_embeddings.py  Offline extraction of the verified model archive
  evaluate_retrieval.py  Shared metric runner for both search methods
  evaluate_responses.py  Offline drafts and opt-in live model comparison
tests/
  test_app.py      Phase 1 HTTP contract and static asset tests
  test_tickets.py  Ticket API, SQLite, and seed tests
  test_classification.py  Classifiers, migration, API, and evaluation tests
  test_knowledge.py  Document, ChromaDB, ticket evidence, and safety tests
  test_responses.py  Draft, policy citation, provider mock, and workflow tests
AGENTS.md          Development rules
AI_USAGE.md        AI assistance and human review notes
LLM_PROVIDER.md    Provider setup, costs, and usage limits
PROJECT_SPEC.md    Product requirements and architecture
ROADMAP.md         Phase status and hackathon planning
```

