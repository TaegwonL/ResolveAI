# ResolveAI V1 architecture

```mermaid
flowchart TD
    Browser["Browser workspace · six screens"] --> API["FastAPI · Pydantic validation"]
    API --> Tickets["Ticket management and dashboard"]
    Tickets --> SQL["SQLite v5 · SQLAlchemy"]
    API --> Classify["Rule-based classification"]
    API --> Guard["Account security escalation"]
    Classify --> SQL
    Guard --> Review["Operator review and approval"]
    API --> Search["Policy retrieval"]
    Search --> Keyword["Keyword BM25"]
    Search --> MiniLM["Local ONNX MiniLM embeddings"]
    Keyword --> SQL
    MiniLM --> Chroma["Embedded ChromaDB"]
    Chroma --> Search
    Search --> SQL
    Search --> Draft["Local Demo response generator"]
    Draft --> Validate["Versioned citation and evidence checks"]
    Validate --> Review
    Review --> Audit["Ticket history and response revisions"]
    Audit --> SQL
    Classify -. "Approved optional mode" .-> LLM["OpenAI-compatible Chat Completions"]
    Draft -. "Approved optional mode" .-> LLM
```

## Request and data flow

1. Ticket routes persist the inquiry and history in SQLite. Dashboard and workspace queries derive status counts from the database. Static files are limited to `app/static/`. Evaluation question and label files sit outside that directory and have no application endpoint.
2. The local classifier stores an analysis run and leaves label application to the operator. The escalation check separately evaluates the current ticket text for an account security incident. It can require immediate specialist review while leaving the original category and priority unchanged.
3. Keyword retrieval ranks SQLite-backed policy chunks. Semantic retrieval builds a 384-dimensional vector in the local MiniLM ONNX model and queries ChromaDB inside the process. SQLite remains the authority for policy content, version, status and chunk identity. Current original text is available to the reviewer.
4. The deterministic Demo response uses the current retrieval run. Citation checks tie references to exact source chunks and policy versions. Insufficient evidence blocks review submission. Partial coverage also restricts approval. Citations establish the referenced source, while claim applicability and completeness require operator judgment.
5. The operator can edit and submit a draft, verify the source and claims, and acknowledge specialist escalation when required. State and revision checks protect the transition. Approval creates an audit event and records the local review decision.
6. An optional OpenAI-compatible integration supports classification and drafting with structured output validation. It is disabled by default. The approved synthetic benchmark and its independent review status are documented separately. [Release evaluation](RELEASE_EVALUATION.md)

## Evidence selection boundaries

The draft planner matches ticket phrasing to hand-written policy needs tied to specific document and section IDs. It filters the retrieval results to those IDs and uses at most one eligible chunk per section, up to five. A newly added policy can appear in search before it is eligible for an automatic draft. Unrecognized phrasing, another chunk in the same section, and missing matches can all limit coverage.

In the hosted-model drafting path, the model receives only the planner's eligible excerpts. It returns allowed chunk IDs and exact sentence selections in reply order. The application validates the selections and renders the canonical stored chunk for each citation, which can include additional sentences. Evidence status, escalation, and approval gates are application decisions. When the planner has no eligible source it produces a local clarification without a provider call. Citation integrity establishes the source match. A reviewer still judges applicability, completeness and claim grounding.

## Storage and operation

| Store | Data | Lifecycle |
| --- | --- | --- |
| SQLite | Tickets, ticket history, classification runs, policy documents and versions, chunks, retrieval runs, responses and revisions | Startup migrates existing data to schema v5. Ticket change and history operations use database transactions. |
| ChromaDB | Local vectors keyed by canonical SQLite chunk IDs | Build or repair with the CLI while Uvicorn is stopped. Keyword mode can operate without this index. |
| Model directory | Pinned ONNX archive and six local model files | Optional for semantic retrieval. Verify with the bundled preparation script. |
| Evaluation workspace | Separate synthetic questions and labels, generated records and private review mapping | Outside runtime static serving. Release source and opt-in fixtures ship separately. |

The verified topology is one Windows loopback Uvicorn worker with embedded storage. The app has no production authentication or tenancy. [Operations](OPERATIONS.md) · [Security findings](SECURITY_REVIEW.md) · [Provider settings](LLM_PROVIDER.md)

Ticket details read the current specialist review requirement from `GET /api/tickets/{ticket_id}/response-review`. This read-only check derives its result from stored ticket text, confirmed urgency and persisted analysis using the same risk rule as draft review. A rejected draft can leave the response list empty while the operator still sees the specialist warning. Restart recovery uses the stored ticket rather than a saved draft or browser-only error state.
