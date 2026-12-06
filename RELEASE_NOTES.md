# ResolveAI V1.0.0 Release Candidates

## RC.4 GitHub upload candidate

The owner selected the [MIT License](LICENSE) for ResolveAI's project-owned source and accompanying documentation after the RC.4 archive was prepared. The GitHub upload candidate includes the license and documentation updates. The original RC.4 archive retains its verified bytes. Third-party terms remain in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## RC.4 offline safety review

The current submission candidate is `1.0.0-rc.4`. RC.3 retains the completed live benchmark and all original evidence. The independent RC.3 review confirmed 115 source archive entries and nine evaluation fixtures, reproduced the published live aggregates, and reported **144/147** tests passing with three ChromaDB environment-dependent failures. Common credential formats were not detected in that review.

RC.3 already rejected invalid structured drafts before saving them. When no response object existed, the response panel hid the specialist warning. RC.4 adds one read-only ticket review check and surfaces its warning in ticket details. The same stored ticket text, confirmed urgency and persisted analysis drive escalation decisions. The risk rule, validation and approval gates retain their existing behavior. The application records an operator workflow and sends no customer messages.

On the Mock API and loopback UI, the saved Keyword responses for `draft-03` and `draft-23` returned HTTP 502 with an empty response list and no approval action. The warning remained visible after browser refresh and after a new server process reopened the same SQLite file. Attempting approval for the missing response returned HTTP 404. Valid Demo drafts still required the separate specialist acknowledgment.

The local Windows environment passed **149/149** tests, including the existing security tests and two new urgent-draft regressions. It used Python 3.12.16, ChromaDB 1.5.9 and SQLite 3.54.1. `pip check` and all seven JavaScript syntax checks passed. The three failures reported in the independent RC.3 environment were not reproduced in this environment.

No new live provider requests were made. All eleven earlier draft failures repeated a chunk ID. The offline review found no additional citation violations in those outputs and preserved the original aggregate scores. Public hosting remains **FAIL**. [Offline findings](EVALUATION_REPORT.md#v100-rc4-offline-review-of-rc3-evidence) · [Release index](RELEASE_INDEX.md)

## RC.3 completed live benchmark

Prepared on December 4, 2026 for private review. Settings and the OpenAPI schema report `1.0.0-rc.3`. RC.3 updates the release metadata, published Analytics aggregates and documentation. It retains the established local Demo workflow, model configuration, approval guards and dependency pins.

The evaluation reused two valid classifications and completed all remaining synthetic cases. The resumed run recorded 108 API requests and zero retries. Eleven HTTP 200 draft responses were rejected by the existing citation validation. They appear in the failure counts. Independent review remains **Not Evaluated**. Public hosting remains **FAIL**.

Final workspace checks passed on Windows with Python 3.12.16. All 147 tests passed, `pip check` found no broken requirements, and seven browser JavaScript files passed syntax checks. The local Analytics screen rendered the measured values in Demo Mode. [Verified browser capture](docs/screenshots/rc.3/live-evaluation.jpg)

The RC.1 and RC.2 archives, their checksums and the original evaluation report contents are retained. The RC.3 optional fixture ZIP has identical bytes. The private live records, raw replies, blind review packet and condition mapping stay outside the release packages. [Release index](RELEASE_INDEX.md) · [Evaluation summary](RELEASE_EVALUATION.md#rc3-completed-live-benchmark)

## RC.2 final review

Prepared on December 4, 2026 for private review. Settings and the API schema both report `1.0.0-rc.2`. RC.2 aligns version metadata, records bounded live evaluation accounting, and adds screenshots and instructions for a real local MiniLM and ChromaDB demonstration. The application uses its existing Demo workflow and interface.

| Check | RC.2 result |
| --- | --- |
| Full Pytest | 147 passing tests in 8.60 seconds in the existing Windows Conda Python 3.12.16 environment. |
| Dependencies and JavaScript | `pip check` passed. Seven browser JavaScript files passed `node --check`. |
| MiniLM and browser | Indexed 12 current policies and 36 chunks. The semantic search and refund draft returned the current 30-calendar-day clause. Source acknowledgment, separate escalation acknowledgment and insufficient-evidence review blocking all passed. |
| Paid evaluation | One classification request returned HTTP 401. Zero retries and no metered usage. All live conditions remain Not Evaluated. |
| Public hosting | FAIL. Keep the synthetic demo on loopback. |

RC.1 ZIPs and their checksums and the previous evaluation data are preserved. The RC.2 opt-in fixture ZIP has the same bytes as RC.1's. See the [release index](RELEASE_INDEX.md) and [actual evaluation outcome](RELEASE_EVALUATION.md#rc2-actual-api-outcome). Publication, project licensing and actual submission remain pending owner authorization.

## RC.1 preparation record

Prepared on December 4, 2026 for private review. Artifact filenames use `v1.0.0-rc.1` as a release candidate identifier. The package has no Git tag or published release.

## Contents

This candidate retains the Phase 7 application and dependency pins. It adds portable setup, architecture, release evaluation, submission copy, a timed script and shot list, the walkthrough and screenshots, and a source ZIP with a separate opt-in evaluation fixture ZIP. The original evaluation report and Phase 6 captures are preserved. [Release index](RELEASE_INDEX.md)

## Verification

| Check | Result |
| --- | --- |
| Windows project environment | Conda 26.9.4, Python 3.12.16 and SQLite schema v5. |
| Existing environment | 147 Pytest tests passed in 10.80 seconds. `pip check` found no broken requirements. Seven browser JavaScript files passed `node --check`. |
| Fresh Python package install | A new Python 3.12.16 virtual environment with system site-packages disabled installed the pinned requirements from public PyPI. It reused the verified Conda Python as its base. The original environment was preserved. |
| Extracted source and evaluation ZIPs | The clean environment passed all 147 tests in 10.51 seconds and `pip check`. The first run used a custom Pytest base path whose parent directory did not exist after extraction. Creating the scratch parent resolved the setup errors. |
| Workspace and storage | Loopback startup, 30 seeded tickets, 13 registered policy versions with 12 current policies, and local indexing of 36 chunks passed. |
| Source ZIP without evaluation fixtures | Prepared MiniLM from a separate hash-verified archive, seeded and indexed a new SQLite v5 store, started Uvicorn, and verified search and ticket persistence across two server starts. Evaluation label URLs returned HTTP 404. |
| Browser rehearsal | Refund source preview, draft edit and approval, specialist escalation acknowledgment, and insufficient-evidence abstention with blocked review passed. |
| Restart | 33 tickets and two approvals persisted after Uvicorn restarted. Local semantic search returned the current Refund and Return Policy from the retained index. |
| Browser evidence | Nine release screenshots were checked against the corresponding activity. A sandboxed launch initially timed out over loopback. An approved loopback-only launch restored connectivity. |
| Platform coverage | Windows only. The existing model archive was verified and prepared locally. |

## Scope and constraints

Feature freeze covers PDF and DOCX processing, multi-agent workflows, CRM and email integrations, extra providers, frontend framework migration, hybrid retrieval expansion and production authentication. Release changes are limited to packaging and documentation. Public hosting remains **FAIL**. Keep the app and ChromaDB local with synthetic data. [Security decisions](SECURITY_REVIEW.md)

The source ZIP excludes the environment, model, local databases and vector stores, runtime and review output, and evaluation answer files. Use the separate opt-in fixtures to rerun the complete test suite and offline evaluations. Publishing and licensing decisions were pending at the time of this archive.

At RC.1, the optional live integration had been exercised using mocks. Live evaluation and independent human scoring were **Not Evaluated**. The RC.1 preflight recorded zero API requests and US$0 in incurred API cost.
