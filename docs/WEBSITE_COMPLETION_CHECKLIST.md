## Private AI memory follow-up blockers — 2026-12-26

- [x] Review PR #116 encrypted store/API/UI design and runtime private-repository guard.
- [x] Confirm PR #116 branch is 133 ahead / 260 behind current main; keep draft and do not merge blindly.
- [x] Identify auth-throttle regression (current main 5/60s vs PR branch 8/60s); preserve stricter main value.
- [x] Confirm current public repository is rejected by memory store; no memory write or credentials configured.
- [x] Confirm no ChatGPT-facing MCP server/GPT Action is included in PR #116.
- [ ] Owner creates/approves a separate private GitHub repository before live memory persistence can be configured.
- [ ] Reconcile memory feature onto current main after PR #235/#236; preserve 5/60s auth throttle.
- [ ] Design and test a supported ChatGPT-facing read-only integration; do not claim connection until verified.

---

## Final PR #236 verification — 2026-12-26

- [x] Draft PR #236 opened and mergeable against PR #235 branch; stack dependency documented.
- [x] Exact code head 641cbecc561eae5089eb913f15edfdd526aa9274: Tests run 51964547424 passed (663 backend, 6 skipped, 5 warnings; 53 coin-comparison; 46 frontend; JS syntax).
- [x] Futures integration run 51964547391 passed (54 focused tests and full 663 backend suite).
- [x] PostgreSQL migration run 51964547501 passed (migrations, outage/concurrency, schema and idempotent rerun).
- [ ] Owner review/approval of PR #235 then #236; no merge/deploy without explicit approval.

---

