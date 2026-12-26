# Private AI Memory Workspace

**Status:** API/UI implementation exists on the feature branch, but private persistence is BLOCKED. GitHub currently reports the project repository as public. The store's runtime guard correctly refuses to use it. A separate owner-controlled private repository is required before credentials can be configured or the feature can be enabled.

## Design

The memory workspace is a private, owner-only feature. It is not a public user database.

- FastAPI routes live under /api/v1/private-memory/.
- The existing APP_ACCESS_MODE=private and HTTP Basic middleware protect the whole application. The memory routes additionally return 404 when private mode is not enabled.
- Mutations require X-CLDN-Memory-Request: 1, a custom header that ordinary cross-site HTML forms cannot set. CORS is not expanded to unrelated public origins.
- The service creates a bounded JSON snapshot for the duration of a request, then encrypts it with Fernet authenticated symmetric encryption before sending it to GitHub.
- Intended storage is ciphertext-only in a dedicated branch/path of a separate private GitHub repository. The existing private-ai-memory-store branch is in this public project repository and is itself publicly visible; it must not be used for private data. Before every storage load (with a 60-second verification cache), the store checks GitHub repository metadata and fails closed unless private is true.
- GitHub's blob SHA is used as an optimistic concurrency token. Conflicting writes return HTTP 409 and must be retried after reloading the latest snapshot.
- No plaintext memory is written to the Render filesystem, source repository, application logs, or any unauthenticated API response. There is no local SQLite, disk or unencrypted fallback.
- Private-memory responses handled by the application middleware are marked Cache-Control: no-store and Pragma: no-cache, including auth, CORS preflight, request-budget, validation and handled storage errors. Unhandled server-level 500 behavior is not runtime-verified. Read budget is 30 requests/minute; mutation budget is 12 requests/minute, shared per service process.



GitHub metadata currently reports subediujwal/crypto-live-data-network as private=false. The private-ai-memory-store branch exists but inherits public visibility; private-memory/store.enc is absent (HTTP 404). The store's guard rejects this repository before contents access. No memory has been written to that branch. A separate private repository must be created by the owner and selected in AI_MEMORY_GITHUB_REPOSITORY.

## Owner configuration — not yet applied

The live Render service was verified as Free, branch main, auto-deploy off, public IP allowlist, and without configured environment variables. No settings were changed as part of this implementation.

After code review and the owner's separate deployment approval, the owner must set the following variables directly in Render's environment settings:

| Variable | Value |
|---|---|
| APP_ACCESS_MODE | private |
| APP_ACCESS_USERNAME | owner (or another safe username) |
| APP_ACCESS_PASSWORD | A unique strong password, at least 16 characters; use a password manager |
| AI_MEMORY_GITHUB_TOKEN | A fine-grained token restricted to this private repository, Metadata read (GitHub-required) and Contents read/write only |
| AI_MEMORY_ENCRYPTION_KEY | A Fernet key generated locally/offline and backed up securely |
| AI_MEMORY_GITHUB_REPOSITORY | Owner-created separate private repository, e.g. owner/private-memory-store (not this public project repository) |
| AI_MEMORY_GITHUB_BRANCH | private-ai-memory-store |
| AI_MEMORY_GITHUB_PATH | private-memory/store.enc |

Suggested local key-generation command (run on the owner's trusted device; do not paste the result into chat or commit it):

~~~bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
~~~

Create the fine-grained token for the separate private memory repository only. It should have GitHub-required Metadata read and Contents read/write, and no Actions, Workflows, Administration, Issues or Pull Requests permissions. Revoke the token if compromised. The memory service calls the GitHub repository metadata endpoint to verify private visibility and the Contents API for its one configured path and branch; fine-grained token permissions are repository-level, not path-level.

Keep an independent secure backup of the Fernet key. If the key is lost, the encrypted data is unrecoverable. Never place this key in GitHub, .env.example, issue comments, logs, URLs, frontend JavaScript or user-visible outputs.

## Website workspace

The owner-only website workspace supports create, list, search, edit and delete. Editing loads the selected entry through the authenticated GET endpoint and saves changes through PATCH; cancel-edit resets the form. All displayed memory content, titles, tags and error messages are HTML-escaped. The frontend does not persist memory content in localStorage or sessionStorage.

## API contract

All routes require private mode and valid HTTP Basic authentication:

- GET /api/v1/private-memory/status — validates connectivity/decryption and returns configuration status, revision and active entry count, never secrets.
- GET /api/v1/private-memory/entries?limit=50&offset=0 — list recent memories.
- GET /api/v1/private-memory/entries/{id} — fetch one memory.
- POST /api/v1/private-memory/search with JSON body {"query":"...","limit":50} — case-insensitive search over title, content and tags. Search terms are kept out of the URL/query string to reduce exposure in request logs and intermediaries.
- POST /api/v1/private-memory/entries — create a memory; requires the same-origin mutation header.
- PATCH /api/v1/private-memory/entries/{id} — update selected fields; requires the same-origin mutation header.
- DELETE /api/v1/private-memory/entries/{id} — remove an entry from the current snapshot; requires the same-origin mutation header.

Entry limits: 300 total entries; 120-character titles; 8,000-character content; up to 12 tags of 40 characters each; encrypted snapshot size capped at 512 KB. Invalid, oversized, corrupt or unavailable snapshots fail closed.

## Retention and threat-model limitations

1. **Git history:** GitHub Contents API creates a new commit for each update. Deleting an entry removes it from the current snapshot but not previous encrypted snapshots in branch history. Previous versions remain decryptable by anyone who later obtains the Fernet key. The API does not promise cryptographic erasure.
2. **Shared account and authentication throttle:** The HTTP Basic gate is one shared owner password, not separate user accounts, MFA or granular roles. Failed attempts are now limited to 8 per 60 seconds per ASGI peer, with a 2,048-peer map cap, HTTP 429 and Retry-After; successful authentication clears that peer's failure window. This is a process-local coarse control, not a distributed or identity-aware lockout. A proxy that collapses visitors to one ASGI peer can make them share a bucket. Keep access owner-only and use HTTPS.
3. **Secret compromise:** Anyone with both the GitHub token and Fernet key can read or modify memory. Store them separately, restrict token scope and rotate/revoke compromised credentials. No automatic key-rotation workflow exists yet.
4. **GitHub availability/quotas:** Memory reads/writes require outbound HTTPS calls to GitHub. If GitHub is unavailable, data is not served from a stale/plaintext fallback. This small workspace is not intended for high-frequency writes or large attachments.
5. **Render Free:** The service can sleep; its local filesystem is ephemeral and cannot be relied on for data persistence. This design stores no durable memory locally and therefore does not depend on a Render disk or paid database.
6. **Private mode impact:** Setting APP_ACCESS_MODE=private protects the whole dashboard and API, not only memories. It is a deployment-wide access decision and must not be applied without the owner's approval. Production currently remains public.
7. **Provider licensing:** Private memory does not alter provider rights. Do not store or expose source data beyond each provider's terms.

## ChatGPT integration

The current ChatGPT GitHub connector can read and update this project's private documentation when connected, which is the presently available path for project memory in this workflow. The new API exposes stable OpenAPI-described CRUD/search operations for a future supported app/MCP integration. Current official OpenAI documentation states custom MCP server connections are available to Business and Enterprise/Edu workspaces on ChatGPT web, not the Free plan; therefore this branch does not claim direct custom-MCP access on the owner's current Free plan. Re-check plan capabilities before attempting a remote MCP connection.

## Verification still required

- Install cryptography from pyproject.toml and run focused storage/API tests plus the full pytest and Node suites.
- Exact reconciled-head CI passed on 2026-12-26: 307 backend tests passed (1 existing warning), 30 frontend regressions passed, and app.js syntax check passed. This verifies code/tests, not hosted encrypted storage.
- Once the owner configures secrets and separately approves deployment, verify private Basic auth, memory status, encrypted round-trip, concurrency conflict, update/delete, no-store headers and unauthorized/public-mode denial against the deployed exact commit.


### Continuation audit — missing branch and private route fail-closed corrections (2026-12-25)
- [x] The encrypted store now treats a missing file as a new empty store only after verifying that the configured GitHub repository branch is accessible. A missing/inaccessible branch returns a storage-unavailable error rather than falsely reporting a healthy empty store.
- [x] Added a regression for inaccessible storage branch and updated the fake GitHub transport to model the branch preflight.
- [x] Reordered PATCH and DELETE dependencies to check private mode before the mutation header, matching POST. Extended API regression coverage to require HTTP 404 for all private-memory route families while app mode is public.
- [ ] These regression tests remain NOT VERIFIED because GitHub Actions still fails before runner allocation. Do not claim code-test success until a runner executes them.


### Latest CI evidence after memory branch-validation and access-order fixes — 2026-12-25
- Current documented feature head: fdd352590275f9e97d074e10c89cb627143ea0be.
- PR #116 remains draft/open/unmerged. The latest inspected push run 51801446896 / job 160145379219 completed failure before runner allocation; the raw job has runner_id=0, empty runner_name and steps=[]. The most recent PR run 51801431699 / job 160145332410 showed the same result.
- No checkout, dependency installation, pytest, Node syntax validation or frontend test ran. The exact branch test suite remains NOT VERIFIED. This is the existing repository/account Actions runner allocation blocker, not an assertion failure.
- The next unblock is owner-side verification of repository/account Actions settings and hosted-runner availability at no cost, or an authorized local checkout/runtime with Python 3.11+ and Node 22. Do not buy runner capacity or modify billing/secrets.


### 2026-12-25 — Private-memory search privacy hardening
- Changed private-memory search from GET query parameters to POST JSON body so potentially sensitive search terms are not placed in request URLs, browser history, proxy access logs or URL telemetry.
- Added a dedicated private-only 30/minute search budget; search is read-only and does not consume the 12/minute mutation budget. Existing frontend sends the search phrase in the JSON body; legacy GET returns 405.
- Added API regression assertions for POST search, an empty request URL query string, legacy GET rejection, and request-budget coverage.
- Source-level change only at this checkpoint. GitHub Actions exact-head attempts for PR #116 continue to fail before runner allocation; no Python or Node tests have executed. Do not claim tests passed.
- Current branch before this commit: c0c1064b807dcbb779f648dcf8443649f8afcece. PR #116 remains draft and unmerged; production is unchanged. No secrets, Render settings, paid resources or trading actions were touched.
- Next: verify this exact commit through a functioning no-cost test runner, then continue the independent security review (including token permissions, shared-password brute-force controls, Git-history retention and cross-instance concurrency).

### Exact-head continuation result — 2026-12-25
- Private-memory search privacy hardening committed as `d40bf2c72de5a09aebfc0ef6c91fc580906abda3` on `feat/private-ai-memory-workspace-20261225`; PR #116 remains draft/open/unmerged.
- Exact-head push run `51801979232` / job `160147047502` and PR run `51801985182` / job `160147065759` both failed before runner allocation. Both report `runner_id=0`, empty runner name and `steps=[]`; no test command executed.
- Static source audit re-fetched the exact head and confirmed POST-only search route, JSON-body query, frontend POST call without query-string interpolation, regression assertions for empty URL query and legacy GET 405, and dedicated private-only 30/minute search budget. These are source checks, not executed tests.
- Exact CI evidence and no-cost unblock request recorded in GitHub issue #112. No blind retry, paid runner, billing or secrets changes, merge or production deployment.
- Next priority: obtain no-cost executable test runtime, then complete independent security review of encrypted store and authentication. Keep PR #116 draft until full tests and owner security review are complete.


## Authentication abuse-control audit — 2026-12-25

- Independent middleware-order review found that the existing global API request budgets execute inside the HTTP Basic access-control middleware. Consequently, failed Basic-auth requests were rejected before reaching those budgets; the memory route quotas did not protect the login boundary against password guessing.
- Added a bounded process-local failed-authentication window in `app/security.py`: at most 8 attempts per ASGI peer address in 60 seconds; subsequent attempts receive HTTP 429 with a `Retry-After` header. A successful authentication clears that peer's failure window. The implementation uses the ASGI peer address only and deliberately does not trust client-supplied `X-Forwarded-For`.
- The in-memory peer map is capped at 2,048 keys. This is a coarse single-instance control, not a distributed identity-aware lockout. If the hosting proxy presents the same peer address for multiple visitors, they may share a throttle bucket; verify this behavior in the deployed hosting topology before enabling private mode.
- Added focused middleware regression tests for threshold behavior, independent peer buckets and successful-login reset in `tests/test_security.py`.
- Source changes are committed on the feature branch; automated execution is NOT VERIFIED. The latest exact-head Actions run failed before runner allocation (runner_id=0, no steps), so neither these tests nor the full suite ran.
- This does not replace MFA, distributed rate limiting, credential rotation or a managed identity provider. Keep the workspace owner-only and private mode disabled in production until review, test execution, credential configuration and separate deployment approval.


### 2026-12-26 — Private memory response cache-control hardening
- Static review found route handlers set `Cache-Control: no-store` through FastAPI's injected `Response`, but that does not guarantee the header survives exceptions raised by dependencies, validation or storage error handling.
- Added an ASGI middleware scoped to `/api/v1/private-memory/` that replaces any cache directives with `Cache-Control: no-store` and `Pragma: no-cache` on every response start, including 404 hidden-route, 401/429 authentication, 422 validation, 409 conflicts and 503 storage errors.
- Added API regressions for 422 validation, 503 storage-unavailable and public-mode 404 responses. The focused tests are authored but NOT EXECUTED; GitHub Actions runner allocation remains blocked.


## 2026-12-26 — No-store error-path hardening and verification checkpoint

- Added an outer ASGI response-header middleware for `/api/v1/private-memory` so normal route responses, access-control responses, request-budget responses, CORS preflight, validation errors and handled storage errors are marked `Cache-Control: no-store` and `Pragma: no-cache`.
- Regression tests now assert the headers for 401, 404, 422, 503 and CORS preflight paths. The code is committed on the feature branch; tests have not executed because Actions jobs still fail before runner allocation.
- Exact-head push run `51837856734` / job `160261500734` and PR run `51837862475` / job `160261520304` both report `steps=null`, no logs and failure before checkout. This is not a test assertion failure.
- Additional source-level controls checked: private-repository visibility guard, target-branch existence check on an empty store, no plaintext persistence, Fernet encryption, bounded document and payload sizes, SHA conflict handling, private-mode-only quotas, constant-time Basic-auth comparisons, failure throttling and same-origin mutation header.
- The no-store middleware is inside Starlette's server-error wrapper; unhandled server-level 500 behavior has not been runtime-tested. Do not overstate this change as evidence that every possible internal failure has been verified.
- PR #116 remains draft; branch compare against current main is 104 commits ahead / 2 behind. No production settings, secrets, deployment or memory writes were changed.


## Critical visibility correction — 2026-12-26

The project repository is currently public according to GitHub repository metadata (private=false). The private-ai-memory-store branch inherits that public visibility. The intended encrypted file private-memory/store.enc does not exist on that branch. The storage code checks metadata and refuses to access Contents unless the repository is private; do not remove or bypass this guard.

Required owner action: create a separate private GitHub repository for the encrypted memory snapshot, then configure AI_MEMORY_GITHUB_REPOSITORY to that repository after code review and explicit deployment approval. A fine-grained token must be restricted to that private repository with Metadata read and Contents read/write only. The current project repo must never be used as the private-memory backend while public.

This feature is not operationally private yet. No secrets, encryption key, memory entry or hosted write has been created.


## Exact-head CI checkpoint — 2026-12-26

- Reconciled branch head before this documentation update: fbed65db1cfd6b02eff9e50d9147e336c734b922 (merge commit with current main).
- GitHub Actions runs 51894699798 and 51894695379 both completed successfully: 307 backend tests passed with one Starlette/httpx deprecation warning; 30 frontend tests passed, 0 failed; app/web/app.js syntax check passed.
- This does not verify a real encrypted GitHub round-trip because no token or Fernet key exists and the project repository is public. A separate private repository is still required.
