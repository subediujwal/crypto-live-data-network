# Private AI Memory Security Audit — 2026-12-26

## Scope and status

**Critical current finding (2026-12-26):** GitHub repository metadata returns private=false for the project repository. The private-ai-memory-store branch therefore inherits public visibility. The expected private-memory/store.enc file is absent. The store's runtime guard correctly refuses to access Contents unless the repository is private. Do not configure secrets or use this repository for memory. A separate private repository is required.

- Repository: `subediujwal/crypto-live-data-network`.
- Feature branch: `feat/private-ai-memory-workspace-20261225`.
- Draft PR #116: https://github.com/subediujwal/crypto-live-data-network/pull/116.
- Exact reviewed head at audit start: `b7baf9c7ee22e5df7a4043e5643f4dcb0ce164c6`.
- At audit start the branch was diverged from main. This continuation reconciles the branch with current main; exact head and CI must be recorded after the reconciliation.
- No merge, deployment, production setting change, secret configuration or memory write was performed.

## Source-level controls observed

1. **Encryption at rest:** `GitHubEncryptedMemoryStore` encrypts the complete bounded JSON snapshot using Fernet before calling the GitHub Contents API. Decryption requires the server-side `AI_MEMORY_ENCRYPTION_KEY`. Wrong keys/corrupt payloads fail closed.
2. **Private repository guard:** before Contents API access, the store fetches repository metadata and requires `private: true`; the check is cached for 60 seconds. If the configured contents file is absent, the store separately verifies that the configured branch exists before treating it as an empty store.
3. **Credential handling:** the GitHub token and Fernet key are read from server environment variables. The request helper does not expose exception strings and uses HTTPS, bounded timeouts and bounded response reads. No actual token/key was added to source or configured in the hosted service.
4. **Input and storage bounds:** 300 entries maximum; titles up to 120 chars; content up to 8,000 chars; up to 12 tags of 40 chars each; plaintext snapshot up to 350 KB and encrypted snapshot up to 512 KB. The document is schema-validated after decryption.
5. **Concurrency:** a process-local write lock serializes writes within one process. GitHub blob SHA is supplied for updates; HTTP 409 is returned as a conflict instead of overwriting. Cross-process races therefore fail closed at the remote SHA boundary, but no distributed lock exists.
6. **Access control:** private mode protects the dashboard and API using HTTP Basic. Username/password comparisons use `hmac.compare_digest`. The middleware rejects weak/missing passwords and unknown access modes. Failed authentication is throttled to 8 attempts per 60 seconds per ASGI peer, with a 2,048-key state cap.
7. **Request budgets:** private-only process-local budgets are 30 reads/minute, 30 POST searches/minute and 12 writes/minute. They are shared across users on an application process and are not distributed or identity-fair.
8. **Mutation guard/CORS:** mutations require `X-CLDN-Memory-Request: 1`. CORS remains restricted to the existing allowlist, GET/OPTIONS and only Accept/Content-Type request headers; it does not allow the mutation guard header.
9. **No-store:** route handlers already mark successful responses no-store. This audit added `PrivateMemoryNoStoreMiddleware`, registered outermost after CORS, to normalize cache headers for auth, budget, CORS preflight, route-validation and handled storage-error responses. Tests were added for 401, 404, 422, 503 and OPTIONS paths. Unhandled server-level 500 behavior is not claimed as verified because Starlette's ServerErrorMiddleware wraps user middleware.
10. **Frontend:** documentation/source review states memory content is escaped before rendering and is not stored in localStorage or sessionStorage. Search posts its query in a JSON body rather than putting it in a URL.

## Known limitations and residual risks

- HTTP Basic is one shared owner password; there are no user accounts, MFA or granular roles. This is an owner-only workspace, not a multi-user identity system.
- Failed-auth throttling is process-local and keyed to the ASGI peer. It is not distributed. If a proxy presents a shared peer IP, visitors may share the throttle bucket.
- Private memory request budgets and in-process write locks are process-local. GitHub blob-SHA conflict protection prevents stale writes from silently winning, but the feature is not a distributed database.
- GitHub stores successive encrypted snapshots in branch history. Deleting an entry removes it only from the current snapshot; earlier ciphertext commits remain decryptable if the Fernet key is later obtained. This is not cryptographic erasure.
- Key rotation is manual/not implemented. Loss of the Fernet key makes the stored snapshot unrecoverable. Owner must securely back up the key offline.
- A fine-grained GitHub token has repository-level Contents access, not path-only access; scope it to this repository with Metadata read and Contents read/write only.
- `APP_ACCESS_MODE=private` protects the *entire* dashboard/API, not just memory routes. Enabling it is a production-wide access change and requires explicit owner approval.
- The current account has no verified direct ChatGPT connection to the private-memory API. The connected GitHub app is the available project-documentation path; do not claim this API is already callable as ChatGPT memory.
- No live runtime, hosted round-trip, real key/token operation, browser/device test or automated test run has been completed on this exact head.
- No provider or market-data permission issue is resolved by this feature.

## Change made in this continuation

- Added `PrivateMemoryNoStoreMiddleware`, scoped to the private-memory URL prefix and placed outermost after CORS so it wraps auth and request-budget middleware too.
- Added regression tests:
  - failed Basic-auth response carries no-store;
  - validation 422 carries no-store;
  - storage-unavailable 503 carries no-store;
  - public-mode hidden-route 404 carries no-store;
  - allowed-origin GET preflight carries no-store.
- Latest repair head: `b7baf9c7ee22e5df7a4043e5643f4dcb0ce164c6`.

## Test evidence

- Exact-head push run `51837856734`, job `160261500734`: failure before steps; `steps=null`; no logs.
- Exact-head PR run `51837862475`, job `160261520304`: failure before steps; `steps=null`; no logs.
- Therefore no dependency install, pytest, Node syntax check or frontend suite ran. Test execution status: **BLOCKED / NOT VERIFIED**, not passed and not assertion-failed.

## Acceptance path

1. Obtain a working no-cost runner or owner-authorized local checkout/runtime. Run focused memory/store/API/security/request-budget tests, then full pytest and frontend checks on the exact branch head.
2. Reconcile the branch's 2-commit divergence with current main and rerun all checks on the reconciled head.
3. Perform independent code/security review and browser verification.
4. Only after owner review, configure a unique strong Basic password, fine-grained token and Fernet key through the approved secure hosting-secret interface. Never paste them into chat or commit them.
5. Require explicit owner approval before changing the production access mode or deploying. Verify the exact deployed SHA, authentication boundary, encrypted round-trip, conflict behavior, update/delete and response cache headers.
6. Decide and document how the owner accepts Git-history retention, key backup/rotation, and lack of MFA/distributed limits. Do not claim completion until those decisions and tests are resolved.


## 2026-12-26 continuation — repository visibility recheck

- Queried GitHub repository metadata directly: private=false; this contradicts prior documentation that the repository was private.
- Queried branch private-ai-memory-store: branch exists, but inherits public repository visibility.
- Queried private-memory/store.enc on that branch: HTTP 404; no encrypted snapshot file is present.
- The runtime _verify_private_repository() guard checks metadata before Contents access and requires private is True. This is a useful fail-closed control; do not weaken it.
- Operational blocker: the existing project repository cannot be used as private memory storage. The owner must create a separate private repository and configure AI_MEMORY_GITHUB_REPOSITORY to it, after code/test review and explicit deployment approval.
- No token, encryption key, password, memory entry, repository setting or deployment was created/changed.


## Exact-head CI and branch reconciliation — 2026-12-26

- Reconciled PR #116 branch with current main using merge commit fbed65db1cfd6b02eff9e50d9147e336c734b922. Branch compare reports zero commits behind main.
- Exact-head Actions runs 51894699798 and 51894695379 both passed: 307 backend tests passed (1 existing Starlette/httpx deprecation warning), 30 frontend tests passed, and app.js syntax validation passed.
- This is automated code/test evidence only. It does not validate a real GitHub encrypted storage round-trip, because no token or Fernet key has been configured. The current project repository is public and the runtime guard correctly blocks it.
