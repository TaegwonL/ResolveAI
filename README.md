# ResolveAI

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

ResolveAI is an AI-assisted customer support workspace for policy-grounded response drafting with human-in-the-loop approval.

**Release** `v1.0.0-rc.4` · **License** [MIT](LICENSE) · **Python** 3.12 · **Validated Windows tests** 149 passed

GPT-5.4 mini reached **96.67% classification accuracy on 30 synthetic holdout cases** in the RC.3 live evaluation. The small synthetic benchmark measures performance on those cases. Independent human evaluation of answers remains **Not Evaluated**. [Evaluation methods and limitations](RELEASE_EVALUATION.md)

![ResolveAI Overview showing the local demo and synthetic ticket queues](docs/screenshots/release/overview.jpg)

Support teams often have to triage an inquiry, locate the applicable version of a policy, and check the reply before it can go out. ResolveAI connects those steps in one workspace. An operator can see the suggested category and urgency, trace a draft to its sources, and inspect each recorded decision.

## What you can do

- Manage tickets and their history in **Support Inbox**.
- Analyze a ticket with local rules. Confirm or adjust suggested labels before applying them.
- Search versioned policies with keyword BM25 or the local MiniLM embedding model and embedded ChromaDB.
- Generate a deterministic Demo draft from available evidence and open the exact cited policy section.
- Keep the specialist review warning visible on the ticket when a draft fails validation. An operator must check the evidence and acknowledge escalation where required before approving.
- Track live queue counts in **Overview** and inspect synthetic evaluation aggregates in **Analytics**. The workspace includes six screens with light and dark themes.

Version **1.0.0-rc.4** is a local, single-user prototype. The browser uses HTML, CSS, and JavaScript. FastAPI and Pydantic handle validation, SQLAlchemy and SQLite v5 store records, and ChromaDB indexes policy embeddings. [System architecture](ARCHITECTURE.md) · [Release index](RELEASE_INDEX.md)

## Quick start on Windows

Clone the repository from GitHub and open it in PowerShell.

```powershell
git clone https://github.com/TaegwonL/ResolveAI.git
cd ResolveAI
```

If you downloaded the source ZIP, extract it and open PowerShell at the extracted root. Conda and Python 3.12 are required. The local verification used Conda 26.9.4 and Python 3.12.16.

```powershell
$resolveaiConda = (Get-Command conda.exe -ErrorAction SilentlyContinue).Source
if (-not $resolveaiConda) {
    $resolveaiConda = Join-Path $env:USERPROFILE 'miniconda3\Scripts\conda.exe'
}
if (-not (Test-Path -LiteralPath $resolveaiConda)) {
    throw 'Set $resolveaiConda to the path to your Conda executable.'
}

$resolveaiPrefix = Join-Path $PWD '.conda\envs\resolveai'
$env:CONDA_PKGS_DIRS = Join-Path $PWD '.conda\pkgs'
$env:CONDA_REGISTER_ENVS = 'false'
$env:RESOLVEAI_LLM_ENABLED = 'false'
if (-not (Test-Path -LiteralPath (Join-Path $resolveaiPrefix 'python.exe'))) {
    & $resolveaiConda create --yes --prefix $resolveaiPrefix --override-channels --channel conda-forge 'python=3.12' pip
    if ($LASTEXITCODE) { throw 'Conda environment creation failed.' }
}
& $resolveaiConda run --prefix $resolveaiPrefix python -m pip --isolated install --index-url https://pypi.org/simple --no-cache-dir -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.seed_demo
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.seed_knowledge
```

Seeding initializes SQLite, adds 30 synthetic tickets and registers the bundled fictional policies. Repeat seeding preserves existing demo tickets and policy versions. No credential is needed for keyword search or Demo drafts.

### Local model preparation

For semantic search, use the [official Chroma CPU ONNX archive](https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz) for [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). Save it as `data/local/models/all-MiniLM-L6-v2/onnx.tar.gz`. The reference archive is 83,178,821 bytes. Preparation verifies SHA-256 `913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3`. The source archive omits the weights, and the server never downloads them. [Attribution and redistribution terms](THIRD_PARTY_NOTICES.md)

With the server stopped, run:

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.prepare_embeddings
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.seed_knowledge --index
```

### Open the workspace

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix --no-capture-output python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [ResolveAI](http://127.0.0.1:8000/). The [health endpoint](http://127.0.0.1:8000/api/health) returns HTTP 200 and `{"status":"ok","service":"resolveai"}`. The main workspace works offline after setup. The optional [API reference](http://127.0.0.1:8000/docs) fetches Swagger UI assets from a CDN. See the [Windows setup and isolation details](UI_GUIDE.md), [API and operations reference](OPERATIONS.md), and [release verification](RELEASE_NOTES.md).

From the same environment, run:

```powershell
& $resolveaiConda run --prefix $resolveaiPrefix python -m pytest -q
& $resolveaiConda run --prefix $resolveaiPrefix python -m pip check
```

The full suite uses temporary state and requires the separately packaged synthetic evaluation fixtures. The fixture ZIP is excluded from this repository. Obtain it from the project owner and extract it over the source root before running the full suite. Serve only through the documented FastAPI entry point.

## Try the demo

| Scenario | What to look for |
| --- | --- |
| Incorrect product and refund | Analyze, select Semantic (local) for retrieval and draft evidence, generate a Demo draft, verify the original 30-calendar-day clause, and approve with a source acknowledgment. |
| Suspected unauthorized access | Inspect the independent specialist flag. In review, the operator must acknowledge both the sources and escalation. |
| Insufficient policy evidence | The fictional pet insurance question produces an uncited reply that asks for more information, with review submission blocked. |

[RC.2 semantic demo captures](VISUAL_WALKTHROUGH.md#rc2-actual-minilm-semantic-search) · [English demo script](DEMO_SCRIPT.md)

## Evaluation snapshot

| Local experiment | Measured result |
| --- | --- |
| Rule classifier, 30 synthetic holdout tickets | Category accuracy 90.00%, category macro F1 0.8997, priority accuracy 83.33%, CRITICAL recall 66.67% (4/6). |
| GPT-5.4 mini classifier, RC.3 live evaluation on the same 30 synthetic holdout tickets | Category accuracy **96.67%**, category macro F1 **0.9663**, priority accuracy 90.00%, CRITICAL recall **6/6** (100.00%). |
| Account security workflow, 24 synthetic cases (8 positives) | Escalation recall 25.00% → 87.50%, precision 100.00% → 87.50%, false-positive rate 0% → 6.25%. CRITICAL classification recall stayed 25.00%. |
| Retrieval, 30 synthetic holdout queries (6 no-answer) | Recall@5 89.58% Keyword and 71.53% Semantic. No-answer detection 5/6 and 6/6, respectively. |
| Demo drafts, 30 synthetic holdout prompts per condition | Both generated 30/30 replies. Expected policy section coverage was 30/30 Keyword and 23/30 Semantic. |
| Live draft workflows, same 30 prompts per condition | LLM Only completed 30/30, LLM + Keyword 24/30 and LLM + Semantic 25/30. The retrieval workflows together rejected 11 structured drafts on citation validation. |
| RC.4 automated regression suite | **149/149** in the validated Windows environment. The earlier RC.3 local run passed 147/147. Its independent run passed 144/147, with three ChromaDB environment-dependent failures. |

The project authored the synthetic cases and labels. The live evaluation ran on RC.3 using the pinned GPT-5.4 mini snapshot. RC.4 adds the ticket-level escalation warning and its regression coverage. The benchmark scores remain those measured on RC.3. Independent human evaluation of answers, claim grounding and unsupported-claim rate are **Not Evaluated**. [Evaluation and failure cases](RELEASE_EVALUATION.md)

## Known limitations and security

The benchmark uses a small synthetic English holdout. Expected phrase coverage measures literal text matching. The retrieval arms rejected eleven structured drafts with repeated chunk IDs. Keep the app and embedded storage local. V1 lacks production authentication and tenancy. The public-hosting review is **FAIL**. Operator approval records an action in the ticket history and does not send a reply. Optional outbound LLM calls are disabled by default. The draft planner checks hand-written document and section IDs, so newly searchable topics or unfamiliar phrasing can still leave a draft incomplete. With a configured LLM, the model selects evidence excerpts and their order, and the server renders stored source chunks. [Security review](SECURITY_REVIEW.md) · [Evidence selection boundaries](ARCHITECTURE.md#evidence-selection-boundaries) · [Provider documentation](LLM_PROVIDER.md)

ChatGPT assisted with project planning, development instructions, evaluation design and independent source review. Codex assisted with implementation, synthetic materials, tests, analysis and documentation. Project scope, phase approvals and publishing decisions belong to the project owner. [AI assistance](AI_USAGE.md) · [Roadmap](ROADMAP.md)

## License

ResolveAI's project-owned source and accompanying documentation are available under the [MIT License](LICENSE), copyright (c) 2026 Taegwon Lee. Third-party components remain under their respective licenses and notices. [Third-party notices](THIRD_PARTY_NOTICES.md)
