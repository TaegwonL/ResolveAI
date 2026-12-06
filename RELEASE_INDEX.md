# ResolveAI V1 release index

Version `1.0.0-rc.4` prepared for private review on December 4, 2026. Start with the [README](README.md) and [release notes](RELEASE_NOTES.md).

| Item | Location |
| --- | --- |
| Getting started and API operations | [README](README.md) · [API and operations reference](OPERATIONS.md) · [Isolated demo guide](UI_GUIDE.md) |
| Product and system design | [Architecture](ARCHITECTURE.md) · [Project specification](PROJECT_SPEC.md) |
| Devpost materials | [Project description draft](DEVPOST_SUBMISSION.md) · [Organizer checklist and owner tasks](HACKATHON_CHECKLIST.md) |
| Media | [Visual walkthrough](VISUAL_WALKTHROUGH.md) · [Live benchmark screenshot](docs/screenshots/rc.3/live-evaluation.jpg) · [Local MiniLM and ChromaDB search](docs/screenshots/rc.2/semantic-search.jpg) |
| Recording preparation | [English script](DEMO_SCRIPT.md) · [Shot list](DEMO_SHOT_LIST.md) · [Recording guide](DEMO_RECORDING_GUIDE.md) |
| Evaluation | [Release summary](RELEASE_EVALUATION.md) · [Full evaluation report and prior attempts](EVALUATION_REPORT.md) · [Dataset notes](data/evaluation/README.md) |
| Verification and security | [Release notes](RELEASE_NOTES.md) · [Security review](SECURITY_REVIEW.md) · [Roadmap](ROADMAP.md) |
| Attribution | [MIT License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [AI assistance](AI_USAGE.md) |
| Outstanding review | [Independent human review instructions](HUMAN_REVIEW.md) · [Optional LLM provider terms and evaluation limits](LLM_PROVIDER.md) |

## Local packages

The workspace release artifacts sit in `.release-artifacts/`. That directory is excluded from Git.

- `ResolveAI-v1.0.0-rc.4-source.zip` contains application source, synthetic demo tickets and policies, tests, documentation and screenshots.
- `ResolveAI-v1.0.0-rc.4-evaluation-fixtures.zip` contains the opt-in synthetic benchmark questions and labels, identical to the RC.3 fixtures. Extract over the source root for the full suite.
- `SHA256SUMS-rc.4.txt` contains the RC.4 checksums. `AUDIT-rc.4.md` records the package validation. RC.1 through RC.3 archives, checksums and audits remain in the same directory.

The completed RC.3 live metrics, request ledger and 79-reply blind packet are under `.eval-output/vpn-off-resume/`. Give reviewers `blind_review.md` and keep `private_condition_key.json` with the coordinator. Earlier attempt records remain under `.eval-output/phase-5-5-live/` and `.eval-output/rc3-live/`. The original offline packet remains under `.eval-output/phase-7/demo-review-holdout/`. RC.4 offline diagnostics and a checksum record are under `.eval-output/rc4-review/`.

## Review gate

The owner selected the [MIT License](LICENSE) for the project-owned source and accompanying documentation in the GitHub upload candidate. The archived release ZIPs preserve their original contents. Confirm Devpost eligibility and registration, entrant roles, the event contribution timeline, rights to publish, and how to attach the visual walkthrough in the signed-in form. An optional video can be recorded locally with the supplied script. Wait for separate authorization before a Git tag, push, public repository, video upload, or Devpost submission. Public application hosting remains blocked under the current configuration. Independent human scoring remains an open verification item.
