# Repository instructions

## Source of truth and modification boundary

- This repository, `subediujwal/crypto-live-data-network`, is the sole authoritative source of truth for the Crypto Live Data Network project.
- **Do not modify the old website/project (`subediujwal/New-research`) at all.** Do not use its website UI, admin/editor interface, hosting dashboard, runtime filesystem, or repository to make any code, configuration, content, or data changes.
- The current Crypto Live Data Network website is the one being developed. Make its changes only in this authoritative repository, `subediujwal/crypto-live-data-network`, through tracked files and normal Git workflows. Inspect existing work before editing, preserve unrelated changes, and verify changes with relevant tests/audits.
- The current website may be used read-only for diagnosis and post-release smoke tests. Do not edit the deployed instance directly; make changes in this repository and deploy only through the authorized process.
- Production deployment is separate from repository modification and must follow the project's explicit deployment authorization/restrictions. Never imply that a commit is deployed without verifying the live release.
- Do not inspect, edit, deploy, reference as a work target, or otherwise work in `subediujwal/New-research` unless the owner explicitly reverses this restriction. It is the old website/project and is out of bounds.
- If a requested change cannot be made safely in this repository, stop and document the blocker, evidence, attempted steps, impact, and specific help needed in this repository. Do not work around the boundary by editing production directly.

## General project safeguards

- Keep the project non-commercial; do not incur costs, create paid resources, or change subscriptions without explicit owner authorization.
- Do not add exchange credentials, secrets, account access, automated trading, or order execution.
- Distinguish verified live trades from aggregated, cached, stale, fallback, estimated, or unavailable data. Preserve source attribution and licensing constraints.
- Before each task, inspect the current repository state and completion records; avoid duplicating completed work. After each task, test/audit and update durable documentation and handoff records. Never claim unverified completion.


## AI collaboration roster

Follow [docs/AI_COLLABORATION_AGREEMENT.md](docs/AI_COLLABORATION_AGREEMENT.md).

- ChatGPT coordinates implementation, integration, test planning, and evidence-based reporting.
- DeepSeek is the designated quantitative/statistical and code-review partner.
- Gemini provides source-backed research and technical review.
- Grok provides independent adversarial review.
- Claude is not an active project collaborator. Do not assign it work or add Claude-specific dependencies.

Do not claim another agent has inspected, approved, or changed code without verifiable review or commit evidence. Human/agent review is not the same as an API integration or GitHub App installation.
