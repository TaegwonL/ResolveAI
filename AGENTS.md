# ResolveAI Development Rules

## Scope and communication

- Write code, interface copy, and technical documentation in English. Communicate with the project owner in Korean.
- Build and verify changes in the workspace. Follow the approved phase in `ROADMAP.md` and obtain the owner's approval before starting the next phase.
- Obtain advance approval for project-external file changes, paid API use, GitHub pushes, and external deployments.
- Update `PROJECT_SPEC.md` when requirements change and `ROADMAP.md` when phase status changes.

## Implementation

- Use Python 3.12, the `resolveai` Conda environment, and the stack in `PROJECT_SPEC.md`. Use the existing Conda executable by absolute path if PowerShell cannot find it. Keep the project environment inside the workspace.
- Prefer the simplest design that meets the current phase. Add runtime dependencies when an implemented feature needs them.
- Keep Demo Mode usable without API keys. Use only synthetic customer data and policy examples for development, demos, and evaluation.
- Keep external LLM calls disabled by default. Treat ticket text as untrusted data, validate provider output, and require a deliberate operator action to apply suggested labels. Do not record or request hidden reasoning or present model confidence as measured accuracy.
- Keep credentials, personal information, local databases, logs, and vector stores out of GitHub. Put placeholder configuration in `.env.example` and ignore actual `.env` files.
- Keep document text and embeddings local. Treat uploaded content as untrusted evidence, validate its format and size, and render excerpts as text. Confirm model downloads in advance and keep their files in the ignored workspace cache.
- Limit cloud drafting and live evaluations to approved synthetic inputs. Check the call and token limits before running a paid evaluation, and keep provider-reported usage distinct from billing estimates.
- Check that each citation belongs to the current retrieval snapshot and matches the active policy version and original excerpt. Keep citation integrity, evidence coverage, claim grounding, and operator approval separate. Require a fresh review after edits or source changes.
- Keep the UI responsive, keyboard-accessible, and consistent with the SaaS dashboard direction in `PROJECT_SPEC.md`.
- Show database counts and published offline benchmarks in separate UI sections. Expose provider readiness and a credential presence flag without passing keys to the browser. Browser checks use an isolated database and synthetic data.

## Verification and submissions

- Run relevant automated tests in every phase. Record the results and any remaining verification gaps. Claim completion or performance improvements only when supported by tests or measurements.
- Use a repeatable evaluation dataset with expected outcomes. Record dataset versions, methods, and limitations when reporting performance.
- Keep evaluation labels out of classifier input, provider prompts, and runtime data. Identify development and held-out results and report mock provider tests separately from live model measurements.
- Keep retrieval answer keys outside the runtime corpus. Verify citations against the stored version and section before reporting source validity.
- Report whether a draft evaluation measured lexical checks, human claim review, mock behavior, or live model results. Record any remaining gaps before submission.
- Review official hackathon rules before submission. Track sources, AI assistance, and the work completed during each event.
