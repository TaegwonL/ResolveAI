# ResolveAI workspace guide

## Start an isolated demo

Use the Conda variables from the [Windows quick start](README.md#quick-start-on-windows) in a PowerShell session at the project root. Seed the SQLite database and vector store before starting the server. Use a new directory name for a fresh demo. The seed commands preserve existing records.

```powershell
$resolveaiDemo = Join-Path $PWD 'data\local\release-demo'
$env:RESOLVEAI_DB_PATH = Join-Path $resolveaiDemo 'tickets.sqlite3'
$env:RESOLVEAI_CHROMA_PATH = Join-Path $resolveaiDemo 'vectors'
$env:RESOLVEAI_LLM_ENABLED = 'false'
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.seed_demo
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.seed_knowledge --index
& $resolveaiConda run --prefix $resolveaiPrefix python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

If the local MiniLM model has not been prepared, register policies without `--index` and use Keyword search. Prepare the local model before running semantic retrieval. [Model preparation](README.md#local-model-preparation)

## Walkthrough

1. Open **Overview**. The six cards and queue lists come from SQLite. Start a synthetic ticket from **Demo scenarios**, or find one using **Support Inbox**.
2. In **AI Assistant**, analyze the ticket, find relevant policies, and generate a Demo template. Use a citation number to view the original policy section. Check all policy claims and any unanswered points.
3. Save draft edits, submit for review, and confirm the sources. Approve or reject the response. Consult the ticket timeline and revision history to see the saved state changes.
4. Use the unauthorized-access scenario to show the specialist acknowledgment. Use the pet-insurance scenario to show a response blocked by insufficient evidence.
5. Browse or filter versions in **Knowledge Base**. View their original text and check index status. Preview the published holdout aggregates separately in **Analytics**. **Settings** controls the theme and shows local configuration without requesting credentials.

## Browser screenshots

See the [release visual walkthrough](VISUAL_WALKTHROUGH.md) for the final gallery, with policy verification, escalation and insufficient-evidence scenes. The Phase 6 captures below preserve the earlier verification, including the mobile view.

| Screen | Capture |
| --- | --- |
| Overview | [overview.jpg](docs/screenshots/phase-6/overview.jpg) |
| Support Inbox | [support-inbox.jpg](docs/screenshots/phase-6/support-inbox.jpg) |
| AI Assistant | [ai-assistant.jpg](docs/screenshots/phase-6/ai-assistant.jpg) |
| Knowledge Base | [knowledge-base.jpg](docs/screenshots/phase-6/knowledge-base.jpg) |
| Analytics | [analytics.jpg](docs/screenshots/phase-6/analytics.jpg) |
| Dark Mode | [dark-mode.jpg](docs/screenshots/phase-6/dark-mode.jpg) |
| Mobile, 390px viewport | [mobile.jpg](docs/screenshots/phase-6/mobile.jpg) |
