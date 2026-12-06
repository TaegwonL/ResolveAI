# Optional model provider

For the approved synthetic evaluation, use OpenAI Chat Completions with the pinned `gpt-5.4-mini-2026-03-17` snapshot. `gpt-5.4-2026-03-05` supports the same structured-output interface as an alternative for a separately approved comparison. Mini has lower token prices and avoids an integration change. Relative response quality and the project's API access require a live run. [GPT-5.4 mini model card](https://developers.openai.com/api/docs/models/gpt-5.4-mini) · [GPT-5.4 model card](https://developers.openai.com/api/docs/models/gpt-5.4)

## Token prices and estimates

Standard uncached USD pricing was checked against the model cards for Phase 5. The estimates assume 750 input and 250 output tokens per classification and 2,500 input and 450 output tokens per draft. The evaluation estimate assumes 30 classification requests and 90 draft requests.

| Snapshot | Input / output per million tokens | Per classification | Per draft | Full evaluation |
| --- | ---: | ---: | ---: | ---: |
| `gpt-5.4-mini-2026-03-17` | $0.75 / $4.50 | $0.0016875 | $0.0039 | $0.401625 |
| `gpt-5.4-2026-03-05` | $2.50 / $15.00 | $0.005625 | $0.0130 | $1.33875 |

The approved mini evaluation allows up to 120 attempts with zero retries, 12,000 serialized UTF-8 request bytes per attempt, and 512 completion tokens per attempt. A conservative budgeting estimate of 12,512 input and 512 output tokens per attempt gives about $1.41 before taxes at the mini rates. The serialized request cap is a size guard and the conversion to tokens is an estimate. The program's attempt and token caps are distinct from provider billing limits. The evaluator reports observed tokens from returned usage fields and estimates charges from those counts. Usage on a failed request can be unavailable. API billing is managed separately from ChatGPT or Codex subscriptions.

Before each attempt the live runner adds the estimated next request cost to the settled and reserved total. It stops before dispatch if the projected total exceeds $1.50. It estimates request tokens using serialized bytes plus 512 overhead and reserves the full completion limit. Provider-reported usage replaces the reservation when both counts are available. The first classification request doubles as the connection check. A failed initial connection and later access, model, or quota errors can stop the run early. Retrieval arms can return local safe fallback text without consuming a cloud request.

## Configuration

Use the existing workspace Conda environment. Set shell variables only in an approved session. The app reads process environment values and does not load an `.env` file. The real API key belongs in the local process environment provided by the operator, such as `OPENAI_API_KEY`. The names in [the configuration template](.env.example) are placeholders. Settings with a `RESOLVEAI_LLM_` prefix take precedence over equivalent `LLM_` names. For the evaluation, use the official endpoint and exact snapshot.

```powershell
$env:RESOLVEAI_LLM_ENABLED = 'true'
$env:RESOLVEAI_LLM_PROVIDER = 'openai'
$env:RESOLVEAI_LLM_BASE_URL = 'https://api.openai.com/v1'
$env:RESOLVEAI_LLM_MODEL = 'gpt-5.4-mini-2026-03-17'
$env:RESOLVEAI_LLM_TIMEOUT = '30'
$env:RESOLVEAI_LLM_MAX_RETRIES = '0'
& $resolveaiConda run --prefix $resolveaiPrefix python -m scripts.evaluate_responses --split holdout --live-approved
```

Default application settings are 8 seconds for the timeout, 1 retry for transient failures, 512 completion tokens, 20 attempts per process, and a 12,000-byte serialized request cap. The attempt budget is shared by classification and drafting in a process and includes retries. The evaluation uses its own approved limits. Reserve budget across any overlapping workers or sessions at the provider level.

A missing credential stops at preflight before any request or paid-run directory is created. After successful configuration the evaluator exclusively creates `.eval-output/phase-5-5-live/`. A second invocation with that directory in place exits before sending another request. Keep a partial run's ledger to account for attempts whose outcome is unknown, and obtain separate approval before any more paid calls.

In RC.2, the evaluator read the Windows user credential in its Conda subprocess. The first request returned HTTP 401 and consumed one attempt. A later run also stopped on a 401 after two valid classifications. For RC.3, a scoped launcher reused those two classifications, charged all previous attempts against the cumulative limits, and completed the authorized benchmark with zero retries. The one-run CLI still protects the original ledger. [RC.3 result](RELEASE_EVALUATION.md#rc3-completed-live-benchmark)

## Data handling

Draft requests use strict Chat Completions JSON schema without tools. For cloud analysis and drafting through the app, the outbound allowlist permits unchanged bundled demo tickets. Cloud drafts additionally require canonical active policy versions. The approved evaluation sends separately authored synthetic questions, and its retrieval arms send excerpts from the bundled fictional policy corpus. Treat API requests as an external data transfer. OpenAI states that API inputs and outputs are excluded from training by default, unless the customer opts in. OpenAI's abuse monitoring logs can generally be retained for up to 30 days. The adapter requests `store: false`. Provider abuse monitoring is governed separately. [Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs) · [OpenAI API data controls](https://developers.openai.com/api/docs/guides/your-data)
