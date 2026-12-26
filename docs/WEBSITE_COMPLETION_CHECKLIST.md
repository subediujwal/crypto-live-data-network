## Render production configuration audit — 2026-12-26

- [x] Verified backend service is live on main commit bebb6355be0e75ca32a111a3af92e9c910934be9; auto-deploy is off.
- [x] Verified backend service is Free and direct environment key names without reading values.
- [x] Identified static dashboard service source mismatch: old excluded New-research repository, branch website, auto-deploy on; its source was not inspected.
- [ ] Verify whether linked environment groups supply Futures/data-use/storage flags; current direct env listing excludes group variables.
- [ ] Obtain owner approval before migrating the static dashboard service to the authoritative repository or deploying any PR.
- [ ] Verify durable free storage or explicitly accept Render Free ephemeral SQLite limitation.

---

