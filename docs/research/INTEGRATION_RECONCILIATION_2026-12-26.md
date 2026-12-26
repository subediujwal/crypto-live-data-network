# Integration reconciliation checkpoint — 2026-12-26

## Branch and safety boundary

This integration branch was created from the current production `main` head:

- Branch: `integration/main-preserving-provider-gates`
- Base commit: `bebb6355be0e75ca32a111a3af92e9c910934be9`
- Base includes the one-tap continuous scanner, cooldown status UI, stop control, failed-cycle pause, and cooldown-plus-60-second buffer.

This is a staging branch only. It does not change `main`, Render, production environment variables, or provider access.

## Why PR #121 cannot be merged as-is

PR #121 head `8ee009cef318576b0894a5d468ce41eb2cec3306` is draft and GitHub reports it as dirty/non-mergeable against a stale base SHA. A successful CI run exists for code commit `89376f0b94a592b485dbf02e50701895a726d409` (398 backend tests, 1 warning; 29 frontend market-data regressions; JS syntax passed), but that is not the latest branch head.

A direct comparison of overlapping files found that current `main` has later application and scanner functionality that the PR branch lacks:

| File | Current main | PR #121 branch | Risk |
|---|---:|---:|---|
| `app/main.py` | 2,720 lines | 2,075 lines | PR copy would remove newer universe scanner, scan-job worker/store and futures scan/backtest APIs |
| `app/web/app.js` | 1,436 lines | 934 lines | PR copy would remove continuous scanner/cooldown UI functionality |
| `app/web/index.html` | 152 lines | 105 lines | PR copy would remove whole-market scanner/navigation surface |
| `app/exchanges/binance.py` | 469 lines | 456 lines | Main has cooldown-store integration absent from PR copy |
| `app/exchanges/binance_futures_research.py` | 571 lines | 533 lines | Main has persisted cooldown integration absent from PR copy |
| `app/exchanges/coinlore.py` | 997 lines | 863 lines | Main has newer catalogue/cache functionality absent from PR copy |

## Provider data-use gate gap

PR #121 contains the default-deny provider clearance implementation, but current `main` does not yet contain `app/provider_data_use.py`. The inspected main-branch Binance, Coinbase, Kraken, CoinLore, CoinGecko and CoinPaprika adapters do not contain the corresponding clearance guards. PR #240 is marked superseded by PR #121, but the policy changes have not reached main.

Do not enable or probe providers while rights for this hosted, ChatGPT-facing relay remain unresolved. Public/free endpoints do not by themselves establish permission to host, cache, or relay data to an AI service.

## Integration sequence

1. Preserve this branch's current-main base.
2. Port the provider clearance module and zero-network tests as isolated additions first.
3. Adapt each current-main provider adapter without replacing its cooldown, catalogue, caching, or request-budget behavior.
4. Port API/cache-route enforcement into current `app/main.py` surgically; do not replace the file with the PR version.
5. Reconcile the hourly publisher and frontend research-provenance changes against current main.
6. Run the complete backend, frontend, syntax, and workflow tests on this branch.
7. Only after clean CI and a fresh read-only production verification should a PR be considered. No production deployment without explicit approval.

## Current verification

- Feature-branch CI: successful on the exact code commit cited above.
- Current production live scan: not verified; prior Render evidence showed Binance HTTP 418 and no completed candles.
- Provider permissions: not cleared.
- Integration branch: created from current main; no code changes have been ported yet.
- Production deployment/configuration: unchanged.
