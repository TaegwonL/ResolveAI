# ResolveAI · AI OpenBuild submission draft

This editable draft follows the organizer's public checklist. Authenticated field names, character limits, accepted attachment providers and the account-specific submission workflow are **Unverified**. The entrant should replace the placeholders before submitting. [Official requirements](https://ai-openbuild.devpost.com/#requirements) · [Official rules](https://ai-openbuild.devpost.com/rules)

The submission candidate is **ResolveAI V1.0.0 RC.4**. The completed live benchmark was run on RC.3 and its results are retained. RC.4 keeps the specialist review warning visible at ticket level when a draft fails validation.

## Project Name

ResolveAI

## Elevator Pitch

ResolveAI helps support teams turn customer inquiries into policy-backed drafts they can verify and approve, with a separate review step for suspected account compromise.

## Inspiration

A support agent needs to answer quickly and still know which policy applies and why. A plausible response can waste time or cause harm if it cites the wrong version or skips a security concern. We wanted one workspace where the agent can inspect the evidence for a decision before approving it.

## What It Does

An operator creates an inquiry, reviews the suggested classification, retrieves current policy sections, and generates a draft. Each citation opens the original section. For a wrong-item refund request, the local demo uses MiniLM and ChromaDB to retrieve the return policy and its 30-calendar-day window, subject to the original conditions. Suspected account compromise requires a separate escalation acknowledgment. The unsupported fictional pet-insurance question produces a reply requesting more information and blocks review submission. The workspace saves decisions in a ticket timeline.

## How We Built It

The browser uses HTML, CSS and JavaScript. FastAPI and Pydantic validate requests. SQLAlchemy stores tickets, policy versions, analysis, evidence and response revisions in SQLite. BM25 supports keyword search, while all-MiniLM-L6-v2 produces local ONNX embeddings for embedded ChromaDB. The deterministic Demo generator assembles responses from retrieved evidence and checks source references against stored metadata. An operator can edit and approve a draft. Source verification and escalation confirmations are enforced by the review workflow.

## Challenges We Ran Into

Indirect compromise reports slipped through the original urgency rules. We added a separate workflow guard so uncertain classification could still lead to specialist review. We also found that a search candidate can be real and still fail to answer a customer's question, so a weak-evidence draft can remain blocked.

## Accomplishments That We're Proud Of

The local prototype connects ticket triage, versioned search, evidence-linked drafts and operator approval in one workflow. We demonstrated a normal refund case, a separate escalation path and an abstention case. RC.4 passed 149/149 automated regression tests in the validated Windows environment. The earlier RC.3 local run passed 147/147.

## What We Learned

On 30 synthetic retrieval queries, keyword Recall@5 was 89.58% and local semantic Recall@5 was 71.53%. Semantic search correctly withheld results for six of six no-answer cases, and keyword search did so for five. On the separate 24-case security set, escalation recall improved from 25.00% to 87.50%, with one additional false positive. Source integrity and mechanical word checks leave the correctness of individual claims to reviewers.

## What's Next

Complete independent answer review and resolve security requirements before considering a hosted version.

## Built With

Python 3.12, FastAPI, Uvicorn, SQLAlchemy, SQLite, Pydantic, ChromaDB, all-MiniLM-L6-v2, ONNX Runtime, HTML, CSS, JavaScript and Pytest.

## AI Models and Methods

The demonstrated AI component is local MiniLM semantic policy retrieval. Demo Mode also uses a rule-based classifier, BM25, an account security guard and deterministic draft templates. We separately evaluated the optional OpenAI-compatible structured-output path with GPT-5.4 mini. Drafting maps recognizable ticket wording to configured policy document and section IDs. In the optional LLM path the model selects evidence excerpts and their order, and the server renders stored source chunks. Synthetic tickets, policies and evaluation questions were authored for the prototype. [Component and dataset attribution](THIRD_PARTY_NOTICES.md)

## AI Assistance Disclosure

The project owner set the product scope, development phases, approval gates and release decisions. ChatGPT assisted with project planning, development instructions, evaluation design and an independent review of the source packages. OpenAI Codex assisted with architecture, implementation and tests, synthetic fixtures, evaluation tooling, analysis and writing. The entrant should confirm individual contributions and the event-date boundary. [Full disclosure](AI_USAGE.md)

## Evaluation and Limitations

The RC.3 live benchmark completed on synthetic data. On 30 classification cases, category accuracy and CRITICAL recall were 90.00% and 66.67% for the rules, and 96.67% and 100.00% for the live model. On the separate 24-case security set, the workflow guard's escalation recall reached 87.50% with one false positive, and CRITICAL classification recall stayed at 25.00%. In the draft benchmark, LLM Only completed 30/30 replies, LLM + Keyword 24/30 and LLM + Semantic 25/30. The existing one-citation-per-chunk rule rejected eleven structured responses with repeated chunk IDs. Phrase matching measures literal text patterns. Independent human claim review and semantic answer correctness remain **Not Evaluated**. The prototype runs on loopback. [Release evaluation](RELEASE_EVALUATION.md)

## Team and Roles

- **Entrant(s)** — [Owner to add human name and role for each member, up to five.]
- **Eligibility and registration** — [Owner to confirm student, age, geography and registration requirements in Devpost.]
- **Work completed during the event** — [Owner to verify dates and distinguish any pre-existing work or assets.]

## Media and links

Use the [nine release screenshots and visual walkthrough](VISUAL_WALKTHROUGH.md). The video script and shot list are ready for local recording if chosen. Add only owner-approved, reviewer-accessible links. The app's loopback address is for local setup. The repository link, publishing permissions and optional video link are pending owner action.
