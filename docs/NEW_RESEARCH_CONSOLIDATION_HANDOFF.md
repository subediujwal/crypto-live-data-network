# New Research consolidation handoff

Canonical repository: `subediujwal/crypto-live-data-network`  
Feature branch: `feat/new-research-market-movers-widget`  
Source repository: `subediujwal/New-research`

The feature branch adds the official TradingView market-movers widget to the existing market overview as a separately attributed, display-only component, including a visible privacy disclosure about page URL, widget type, symbol and IP processing. It does not replace the canonical frontend/backend or feed research signals. See `docs/NEW_RESEARCH_CONSOLIDATION_AUDIT_2026-12-25.md`.

Pull request #92 is open at https://github.com/subediujwal/crypto-live-data-network/pull/92. Static syntax parsing and source-level integration checks passed, but GitHub Actions push and pull-request checks failed without exposing step logs; a baseline-head run failed too, so the cause is unresolved. Do not merge until CI failure is diagnosed and the full frontend/backend test suites pass. Do not deploy production or change Render service configuration without explicit deployment approval. Keep `New-research` until the canonical integration has been merged and verified.
