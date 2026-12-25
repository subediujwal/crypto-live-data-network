# New-research repository migration audit — 2026-12-25

## Scope and repository roles

Inspected `subediujwal/New-research` default branch `main`, its `website` branch, and open PR #9. Also inspected `subediujwal/crypto-live-data-network` default branch `main`.

These are not simple duplicate repositories:

- `crypto-live-data-network` is the private FastAPI market-data/research API and its own dashboard.
- `New-research` contains a separate React/Vite USDⓈ-M Futures research website. Its `website` branch contains the deployed website source, Render configuration, build workflow, backend proxy, audit reports, licensing documentation and deployment handoff.
- New-research PR #9 is an open homepage redesign against that website's `website` branch. Its PR description says the Render static site is connected to New-research, not to crypto-live-data-network. Copying its React/Vite source into the FastAPI repository would not be a safe file-only migration and could break deployment assumptions.

## Files copied to crypto-live-data-network

A migration branch was created:

`chore/migrate-new-research-assets-20261225`

The following files were copied from New-research `main`:

- `scripts/publish_hourly_snapshot.py`
- `tests/test_hourly_snapshot.py`
- `.github/workflows/hourly-archive-tests.yml`
- `docs/DATA_LICENSE_AND_ATTRIBUTION.md`
- `docs/research/hourly/README.md`

The publisher User-Agent was renamed from NewResearch to CryptoLiveDataNetwork. The archive README was edited to state that publisher activation is pending consolidation with the existing publisher/workflow in the destination repository.

## Important integration caution

The destination already has `scripts/publish_hourly_research.py`, `.github/workflows/hourly-research.yml`, and `docs/research/latest.json` / `history.json`. The migrated publisher writes to a separate `docs/research/hourly/` archive and includes stricter Binance-only eligibility checks, last-good preservation and explicit attempt status. It is intentionally NOT activated by a second publishing workflow yet. First consolidate the two publishers and decide one canonical archive path/workflow. The added workflow only runs the migrated unit tests.

The Binance license statements are copied project notes, not a new independent legal determination. Recheck the official provider terms before public redistribution or any change in use. No commercial permission is implied.

## Verification and release state

- GitHub API confirmed the migration branch and five file commits.
- Exact-head automated test result is pending PR CI.
- No application routes, production deployment, Render settings, secrets, paid resources or scheduled publishing were changed.
- No files were deleted from New-research.

## What remains in New-research and why it must not be deleted yet

The `website` branch has 37 tree entries, including the React/Vite website source (`src/App.tsx`, `src/style.css`, `src/research-engine.js`), `render.yaml`, `package.json`, `backend/`, the website build workflow, audit reports, licensing notes and deployment handoff. PR #9 is an open redesign for that distinct website. Those files are not included in this API-only migration because they are a separate deployable application, not drop-in files for the FastAPI project.

## Required next steps

1. Wait for and inspect exact-head CI on the migration PR.
2. Review and merge the safe archive/documentation migration only after tests pass.
3. Separately decide whether the React/Vite website should remain a distinct deployed product or be deliberately consolidated into the FastAPI dashboard. If consolidation is chosen, port its functionality deliberately with build/deployment/test changes; do not bulk-copy or delete its only source.
4. Keep New-research until its website branch, PRs, audit history, deployment configuration and unique source have been preserved and the replacement is verified.


## Additional website source preservation

After the initial audit, the full 28-file tree from New-research `website` branch was copied into `apps/new-research-futures-website/` on the same migration branch. The copy includes the React/Vite application, backend proxy, package/build configuration, Render blueprint, redirects, public report index, website build workflow, capacity roadmap, licensing file, handoff, and production/research audit reports. The four files modified by open PR #9 (`src/App.tsx`, `src/style.css`, `scripts/audit-research-ui.mjs`, and `docs/NEXT_AGENT_HANDOFF.md`) were copied from PR #9's feature head, not the older website branch snapshot.

This preserves the website source as a subdirectory in the destination repository, but does not make it the root application or switch the Render static site's repository/branch. The nested `render.yaml` and nested workflow are archival/project files and are not automatically active from their nested location. The original New-research repository still contains PRs, issues, branches and commit history that a file copy does not preserve.

Updated copied website tree: 28/28 files copied successfully. Exact-head tests for the migration PR are still pending; do not delete New-research until CI passes and the copied source is independently validated/build-tested from its new subdirectory.

A root-level CI workflow `.github/workflows/migrated-futures-website.yml` was added to run `npm test` and `npm run build` from the copied website subdirectory. The website's original nested workflow is preserved as source but is not automatically active there.


## Production deployment dependency

New-research PR #9's description explicitly identifies `subediujwal/New-research`, branch `website`, as the repository/branch connected to the Render static website. Therefore, deleting New-research before a separately approved Render source migration would sever the known source-of-truth path for future website builds/deploys. The source has been copied into this repository, but Render still needs an intentional root-directory/repository/branch change and a verified deploy. No such production change was made or authorized as part of this file migration.


## 2026-12-25 — Exact-head CI recheck

Rechecked PR #102 head `3d30c35f8cdff7655e89161800cc3b0587e421e3` after the previous session. All three associated workflow runs are completed with conclusion `failure`:
- Hourly archive tests: run `51775279992`; job `160061864747` has `runner_id=0`, empty `runner_name`, and `steps=[]`.
- Migrated Futures website build: run `51775280105`; job `160061865433` has `runner_id=0`, empty `runner_name`, and `steps=[]`.
- Root Tests workflow: run `51775280057`; run metadata confirms failure on the same exact head. The job-detail endpoint returned 404 during this recheck, so its runner/step fields could not be independently re-read in this session.

The two inspectable jobs ended about eight seconds after creation without any runner allocation or executed steps. Therefore neither the archive tests nor the Vite website tests/build have been demonstrated to pass or fail at the source-code level. These are infrastructure/setup failures, not test assertion failures. Do not mark CI green, merge PR #102, or delete New-research. A local shallow clone was also attempted from this environment but DNS resolution for github.com failed; no local test execution occurred. No production configuration or deployment was changed.
