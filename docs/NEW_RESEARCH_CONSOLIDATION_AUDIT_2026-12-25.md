# New Research consolidation audit — 2026-12-25

## Objective
Consolidate selected, non-duplicative functionality from `subediujwal/New-research` into the canonical `subediujwal/crypto-live-data-network` repository without replacing the existing FastAPI application or its `app/web` frontend.

## Baseline comparison
The canonical repository already contains global coin search, separate-tab asset research profiles, daily candlestick charts, Binance Futures research, hourly research reports, a report catalogue, provider attribution, and source-quality controls. The New Research React/Vite application overlaps substantially with these capabilities. Copying its complete frontend or backend would create duplicate application surfaces and risk replacing the canonical API/UI.

## Selected integration
- Added the official TradingView market-movers web component to the existing market overview.
- Preserved provider branding and direct attribution links.
- Added visible disclosure that the widget is an independent third-party display; it is not the source of truth for application data and is not used in research signal calculations.
- Kept the fallback text and full-market-list link available if the widget script cannot load.
- No TradingView quote is scraped, stored, transformed, or passed to any analysis function.

## Deliberately not copied
- React/Vite application shell and separate backend: duplicate the canonical website/API.
- Direct browser-to-Binance Futures polling and top-ten signal engine: the canonical application already has its own source-aware, read-only Futures research API and signal workflow.
- Separate coin research charts and report catalogue: equivalent canonical functionality already exists with different source contracts and data-quality semantics.
- Provider-specific data from other aggregators: no new data provider or redistribution rights are assumed by this integration.

## Safety, cost and deployment
- No paid service, database, API key, exchange credential, private account endpoint, trading capability, or automatic order action was added.
- The widget loads from TradingView's official widget host. TradingView documents Market Overview as a Web Component with built-in provider data and says the widgets are free to embed. Quote coverage may be real-time, delayed or end-of-day depending on market.
- TradingView's widget FAQ says widgets do not set cookies but does process the embedding page URL, widget type, displayed symbol and visitor IP for correct operation. A visible privacy note and FAQ link were added.
- Official provider references: [Market Overview widget documentation](https://www.tradingview.com/widget-docs/widgets/watchlists/market-overview/), [widget getting started](https://www.tradingview.com/widget-docs/getting-started/), and [general widget FAQ](https://www.tradingview.com/widget-docs/faq/general/).
- The widget is optional and may be unavailable due to browser/network restrictions.
- This change is on feature branch `feat/new-research-market-movers-widget`; it does not change Render service configuration and does not deploy to production.
- Do not delete `New-research` until this consolidation is reviewed, merged into the canonical repository, and the canonical website has been verified.

## Verification plan
- JavaScript syntax check: `node --check app/web/app.js`.
- Frontend regression suite: `node --test tests/frontend_market_data.test.cjs`.
- Backend suite: `pytest -q`.
- Review the feature-branch diff and GitHub Actions result before merging.
- After merge, separately verify the live website in desktop and iPhone/Safari browsers. A successful build does not prove TradingView widget availability or live market-data access.

## Verification update
- JavaScript syntax parsing for `app/web/app.js`: PASS.
- JavaScript syntax parsing for `tests/frontend_market_data.test.cjs`: PASS.
- Static integration checks: PASS for widget mount, official script URL, provider attribution, delayed-data disclosure, full-market-list link, CSS, single initialization, and separation from application signal data.
- GitHub Actions push runs and the pull-request run failed. The connected GitHub interface reports the job with no step details/log URL, and its log download returned a missing-blob response. A baseline-head run failed as well, so the failure is not yet attributable to this patch. Full CI verification remains unresolved.
- Pull request #92 is open: https://github.com/subediujwal/crypto-live-data-network/pull/92. GitHub reports it mergeable but its merge state is unstable while checks are failing.

## Status
Implementation and documentation are committed to the feature branch. PR review is open; do not merge while CI failure remains unexplained. No production deployment or source-repository deletion has occurred.
