# Render release checkpoint — 2026-12-26

- Backend Render service: Free, branch main, auto-deploy off, live commit bebb6355be0e75ca32a111a3af92e9c910934be9 (PR #234 Spot one-tap scanner). PRs #235/#236 are not deployed.
- Direct service env key names: APP_ACCESS_MODE, APP_ACCESS_USERNAME, APP_ACCESS_PASSWORD, BINANCE_DATA_ACCESS_ENABLED, UNIVERSE_SCAN_BINANCE_ENABLED. Values were not read. Service-level list omits linked environment groups; Futures flags, SCAN_JOB_STORAGE and AI_MEMORY_* may be group-supplied and are therefore unverified.
- No verified durable store setting; default is local SQLite on Render Free, which is ephemeral. Cooldown/job state may be lost on restart/spin-down.
- Separate Render static dashboard service auto-deploys branch website from excluded repo subediujwal/New-research. Source was not inspected or modified. This mismatch requires owner approval to correct; do not deploy/change it.
- No environment changes, deploys or live provider requests were made.

---

