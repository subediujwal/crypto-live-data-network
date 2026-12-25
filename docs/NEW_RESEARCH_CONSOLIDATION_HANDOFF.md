# New Research consolidation handoff

Canonical repository: `subediujwal/crypto-live-data-network`  
Feature branch: `feat/new-research-market-movers-widget`  
Source repository: `subediujwal/New-research`

The feature branch adds the official TradingView market-movers widget to the existing market overview as a separately attributed, display-only component. It does not replace the canonical frontend/backend or feed research signals. See `docs/NEW_RESEARCH_CONSOLIDATION_AUDIT_2026-12-25.md`.

Before merge: inspect the complete diff; run `node --check app/web/app.js`, `node --test tests/frontend_market_data.test.cjs`, and `pytest -q`; confirm GitHub Actions passes. Do not deploy production or change Render service configuration without the required explicit deployment approval. Keep `New-research` until the canonical integration has been merged and verified.
