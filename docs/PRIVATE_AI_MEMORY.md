# Private AI Memory Workspace — rebased implementation

**Status:** Backend API, encrypted GitHub snapshot store, owner-only website UI and automated tests have been ported onto a fresh feature branch based on the current scanner stack. The feature is not enabled in production. Real encrypted persistence remains blocked until the owner creates/approves a separate private GitHub repository and configures secrets through Render after code review and explicit deployment approval.

## Security design

- FastAPI routes live under `/api/v1/private-memory/`.
- Existing `APP_ACCESS_MODE=private` and HTTP Basic middleware protect the whole application. Memory routes also return 404 unless private mode is enabled.
- Current main's authentication abuse control is preserved: at most 5 failed Basic-auth attempts per ASGI peer within 60 seconds. The stale PR #116 change to 8 attempts is deliberately not carried forward.
- Mutations require `X-CLDN-Memory-Request: 1`. CORS explicitly allows PATCH/DELETE and that header only for the existing allowlisted origins.
- Read, search and mutation endpoints have separate private-only global request budgets.
- A bounded JSON snapshot is encrypted with Fernet authenticated symmetric encryption before it is sent to GitHub. No plaintext disk cache or local fallback exists.
- The configured GitHub repository is checked through the GitHub metadata API and must report `private=true`. The application now also requires an explicit `AI_MEMORY_GITHUB_REPOSITORY` value and rejects the project repository name even if it later becomes private. This prevents a missing setting from silently selecting the public source repository.
- GitHub blob SHA optimistic concurrency prevents stale writers from silently overwriting a newer snapshot.
- All private-memory responses, including auth/CORS/validation/storage errors, are marked `Cache-Control: no-store` and `Pragma: no-cache`.

## Storage setup — intentionally not configured

The owner must create a separate private GitHub repository (for example, `<owner>/crypto-live-data-private-memory`) and configure:

| Variable | Purpose |
|---|---|
| `APP_ACCESS_MODE` | `private`; protects the entire app, not just memory |
| `APP_ACCESS_USERNAME` | Owner username |
| `APP_ACCESS_PASSWORD` | Unique password, minimum 16 characters |
| `AI_MEMORY_GITHUB_TOKEN` | Fine-grained token restricted to the separate private repo; Metadata read + Contents read/write only |
| `AI_MEMORY_ENCRYPTION_KEY` | Fernet key generated and backed up offline |
| `AI_MEMORY_GITHUB_REPOSITORY` | Explicit separate private repository |
| `AI_MEMORY_GITHUB_BRANCH` | Defaults to `private-ai-memory-store` |
| `AI_MEMORY_GITHUB_PATH` | Defaults to `private-memory/store.enc` |

Never paste secrets into chat or commit them. Do not set production variables or enable private mode without the owner's separate deployment approval. The project repository is public; its existing branch `private-ai-memory-store` inherits public visibility and must never be used for memory.

Generate a key on the owner's trusted device (do not share the output):

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## UI and API

The website provides create/list/search/edit/delete. Search uses a POST JSON body so search terms do not appear in URLs. Frontend content is escaped and not stored in localStorage/sessionStorage. UI requests use same-origin credentials because the authoritative dashboard is served by the same API origin.

Routes:
- GET `/api/v1/private-memory/status`
- GET `/api/v1/private-memory/entries`
- GET `/api/v1/private-memory/entries/{id}`
- POST `/api/v1/private-memory/search`
- POST `/api/v1/private-memory/entries`
- PATCH `/api/v1/private-memory/entries/{id}`
- DELETE `/api/v1/private-memory/entries/{id}`

## Important limitations

1. GitHub commit history retains previous encrypted snapshots after an entry is deleted. Deletion from the active snapshot is not cryptographic erasure.
2. Anyone who obtains both the GitHub token and Fernet key can read/modify the data. Keep them separate and back up the key securely.
3. GitHub is a small personal snapshot store, not a high-frequency database. Concurrent writes return conflict and must be retried after reload.
4. Private mode protects the entire dashboard/API. It is a deployment-wide access decision.
5. No real GitHub round-trip has been performed; the fake-transport tests prove encryption/logic only.
6. The project remains on Render Free. Its filesystem is ephemeral; memory is therefore designed to persist only in the separate private GitHub repository, never in local files.
7. Provider data rights are separate. This memory workspace does not grant any right to store or relay Binance/Bybit market data.

## Current branch and verification

- Branch: `feat/private-ai-memory-workspace-rebased-20261226`, created from the current Futures/SQLite feature stack, not from stale PR #116.
- Backend modules, API, tests, request budgets, frontend UI, styles and tests have been ported.
- Added CORS regression coverage for PATCH/DELETE and the custom mutation header.
- Added regression tests requiring an explicit separate memory repository and rejecting the project repository as a target.
- Exact-head GitHub Actions passed on commit `d0ca4a0b809924ced7c1a3938a3fc6dde05ec7f0`: 685 backend tests passed, 6 skipped, 5 warnings; 53 coin-comparison regressions passed; 47 frontend tests passed; JavaScript syntax passed. PostgreSQL migration workflow also passed. These are code tests using a fake GitHub transport, not a real private-repository persistence round-trip. No live secrets, private repository, Render changes, merge or deployment exist.


## Exact-head CI result

- Tests run `51967608610`: 685 backend passed, 6 skipped, 5 warnings; 53 coin-comparison tests passed; 47 frontend tests passed; JavaScript syntax passed.
- PostgreSQL migration run `51967608608`: passed.
- The first CI attempt caught a missing cryptography dependency. Added `cryptography>=42` to `pyproject.toml` and verified the corrected dependency install in the successful run.
- Real private repository persistence remains blocked pending owner setup and explicit deployment approval.


## Base-stack update — Futures server-side cooldown enforcement (2026-12-26)

- The base scanner stack now independently checks persisted `binance_futures` cooldown in POST /api/v1/scanner/futures/scan before job creation. Active cooldown returns 429 + Retry-After with no job; malformed/unavailable state returns 503 fail-closed. Direct API callers cannot bypass the browser guard.
- Base branch exact head `469f25523aea5bef18c3d515b534829cd5250607`: Tests run `51968336906` passed (666 backend, 6 skipped, 5 warnings; 53 coin-comparison; 47 frontend; JS syntax); Futures integration `51968336883` passed (57 focused plus full backend); PostgreSQL migrations `51968336904` passed.
- The same code and scanner test updates were ported to this memory branch. Exact code head `327a26066475fa193f0ad2448854811798498b32` passed Tests run `51968391673` (688 backend, 6 skipped, 5 warnings; 53 coin-comparison; 47 frontend; JS syntax) and PostgreSQL migration run `51968391653` passed.
- No live exchange request or production deployment. Provider-use clearance and Render Free durable storage remain blockers.
