# ResolveAI · Visual walkthrough

The captures show isolated Windows loopback runs on December 4, 2026 with synthetic tickets, fictional Harbor Finch Commerce policies, local rules and deterministic Demo templates. The RC.2 semantic search capture is the representative AI demonstration image. The RC.1 gallery preserves the broader workflow.

## RC.3 published evaluation

Analytics displays measured synthetic classification and draft results from GPT-5.4 mini beside the original baselines. The live benchmark remained separate from the local Demo Mode. See the [evaluation summary](RELEASE_EVALUATION.md#rc3-completed-live-benchmark) for the eleven rejected drafts and the status of independent claim review.

![RC.3 Analytics showing measured GPT-5.4 mini classification and draft results](docs/screenshots/rc.3/live-evaluation.jpg)

## RC.2 actual MiniLM semantic search

In Knowledge Base, select **Semantic (local)** and ask “What is the return window for stock physical products?” The MiniLM ONNX model embeds the query locally and embedded ChromaDB returns the current **Refund and Return Policy v1**, including the 30-calendar-day return window and its scope. The index shows 12 current documents and 36 chunks.

![RC.2 local Semantic search returns the current refund policy from ChromaDB](docs/screenshots/rc.2/semantic-search.jpg)

In the AI Assistant, choose **Semantic (local)** in both search controls for the wrong-product scenario, then generate with **Demo template**. The draft had sufficient evidence. Citation [1] opened the canonical policy section. The rehearsal then saved a greeting edit and approved after source acknowledgment.

![RC.2 ticket with a locally retrieved semantic match and a successful Demo draft](docs/screenshots/rc.2/semantic-draft.jpg)

![RC.2 source preview opened from the return-window citation](docs/screenshots/rc.2/semantic-source.jpg)

The RC.2 browser run also reconfirmed the security and insufficient-evidence safeguards below. Analytics still shows the existing offline holdouts. The hosted-model attempt stopped at authentication and yielded no live scores. Settings and the OpenAPI schema report version `1.0.0-rc.2`.

![RC.2 Analytics with measured local aggregates and live evaluation marked Not Evaluated](docs/screenshots/rc.2/analytics-live.jpg)

![RC.2 Settings with the application version, offline mode and indexed policies](docs/screenshots/rc.2/settings-version.jpg)

## RC.1 gallery

### 1. Overview

The workspace starts with 30 seeded synthetic tickets. The operational totals come from SQLite. The system card identifies Demo Mode and the optional LLM configuration.

![Overview showing the support queues and local system status](docs/screenshots/release/overview.jpg)

### 2. Support Inbox

Find and open a synthetic inquiry from the queue. Creation dates and ticket status come from stored records.

![Support Inbox listing synthetic inquiries with status and filtering controls](docs/screenshots/release/inbox.jpg)

### 3. Unified AI Assistant

A synthetic customer received the wrong stock physical product. The operator analyzes the ticket, retrieves policies and generates a deterministic Demo reply in the same workspace.

![AI Assistant showing the incorrect product ticket and policy-backed workflow](docs/screenshots/release/ai-assistant.jpg)

### 4. Verify the original source and approve

Citation [1] opens **Refund and Return Policy v1**. The original section gives a 30-calendar-day window for stock physical products and lists the applicable conditions. In the rehearsal, the operator edited the greeting, checked the source and approved. The timeline stored the edit and approval.

![Original policy preview for the 30-calendar-day return window](docs/screenshots/release/policy-source.jpg)

### 5. Review suspected account compromise

The security scenario recommends a specialist separately from the ticket label. The draft cites **Account Security Policy v1**. Approval is disabled after source acknowledgment alone and becomes available after the specialist escalation acknowledgment.

![Security review shows the mandatory escalation acknowledgment and blocked approval](docs/screenshots/release/security-escalation.jpg)

### 6. Stop on insufficient evidence

The fictional pet insurance question produced one search candidate. The evidence decision was Insufficient, so the Demo reply asks for clarification, emits no citations and blocks submitting the draft for review.

![Insufficient evidence and a clarification draft beside the unrelated search candidate](docs/screenshots/release/insufficient-evidence.jpg)

### 7. Knowledge Base

Policy versions are stored with their current status and local index state. The clean demo indexed 12 current documents and 36 chunks.

![Knowledge Base showing fictional policy versions and index status](docs/screenshots/release/knowledge-base.jpg)

### 8. Analytics

Operational ticket data and published synthetic evaluation aggregates appear in distinct areas. The release evaluation describes dataset sizes, failure cases and the outstanding live and independent human evaluations.

![Analytics showing metrics from the synthetic workspace and evaluation area](docs/screenshots/release/analytics.jpg)

### 9. Dark Mode

The same local Overview displayed in the dark theme after the three rehearsed flows. Two approvals and 33 tickets were visible in the workspace.

![Dark theme Overview after the three synthetic demo scenarios](docs/screenshots/release/dark-mode.jpg)

[Full evaluation](RELEASE_EVALUATION.md) · [Demo script](DEMO_SCRIPT.md) · [Submission draft](DEVPOST_SUBMISSION.md)
