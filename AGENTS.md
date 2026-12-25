# Repository instructions

## Source of truth and modification boundary

- This repository, `subediujwal/crypto-live-data-network`, is the sole authoritative source of truth for the Crypto Live Data Network project.
- **Never modify the live/deployed website directly.** Do not use the website's browser UI, admin/editor interface, hosting dashboard, or runtime filesystem to make code, configuration, content, or data changes.
- Make all project modifications in this repository through tracked files and normal Git workflows. Inspect existing work before editing, preserve unrelated changes, and verify changes with relevant tests/audits.
- The deployed website may be used read-only for diagnosis and post-release smoke tests. Do not treat read-only access as permission to edit it.
- Production deployment is separate from repository modification and must follow the project's explicit deployment authorization/restrictions. Never imply that a commit is deployed without verifying the live release.
- Do not inspect, edit, deploy, reference as a work target, or otherwise work in `subediujwal/New-research` or another repository for this project unless the owner explicitly reverses this restriction.
- If a requested change cannot be made safely in this repository, stop and document the blocker, evidence, attempted steps, impact, and specific help needed in this repository. Do not work around the boundary by editing production directly.

## General project safeguards

- Keep the project non-commercial; do not incur costs, create paid resources, or change subscriptions without explicit owner authorization.
- Do not add exchange credentials, secrets, account access, automated trading, or order execution.
- Distinguish verified live trades from aggregated, cached, stale, fallback, estimated, or unavailable data. Preserve source attribution and licensing constraints.
- Before each task, inspect the current repository state and completion records; avoid duplicating completed work. After each task, test/audit and update durable documentation and handoff records. Never claim unverified completion.
