const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");

const webDir = path.join(__dirname, "..", "app", "web");
const source = fs.readFileSync(path.join(webDir, "app.js"), "utf8");
const html = fs.readFileSync(path.join(webDir, "index.html"), "utf8");
const cssForTest = fs.readFileSync(path.join(webDir, "styles.css"), "utf8");
const start = source.indexOf("async function loadPrices(){");
const end = source.indexOf("\n}\n\nconst compactUsd", start);
assert.notEqual(start, -1, "dashboard price loader must exist");
assert.notEqual(end, -1, "dashboard price loader must be complete");
const loaderSource = source.slice(start, end + 2);

function harness(get) {
  const elements = new Map(["btc-price", "btc-meta", "eth-price", "eth-meta"].map(id => [id, { textContent: "" }]));
  const context = {
    pricesLoading: false,
    nextPriceRefreshAt: 0,
    Date,
    Number,
    Promise,
    get,
    fmt: (value, quote) => value == null ? "—" : String(value) + " " + quote,
    $: id => elements.get(id) || { textContent: "" },
  };
  const loadPrices = vm.runInNewContext("(" + loaderSource + ")", context);
  return { loadPrices, elements, context };
}

const freshTrade = (price, product) => ({
  exchange: "coinbase", symbol: product, price,
  source_timestamp: new Date().toISOString(),
  received_at: new Date().toISOString(),
  data_status: "verified_recent_trade", live_verified: true,
  freshness: { age_ms: 1200, max_age_ms: 30000 },
});

test("dashboard price cards request Coinbase native USD products", async () => {
  const requested = [];
  const h = harness(async url => {
    requested.push(url);
    return url.includes("BTC-USD") ? freshTrade("67000", "BTC-USD") : freshTrade("3500", "ETH-USD");
  });
  await h.loadPrices();
  assert.deepEqual(requested.sort(), [
    "/api/v1/last-trade/coinbase/BTC-USD?max_age_seconds=30",
    "/api/v1/last-trade/coinbase/ETH-USD?max_age_seconds=30",
  ]);
  assert.equal(h.elements.get("btc-price").textContent, "67000 USD");
  assert.equal(h.elements.get("eth-price").textContent, "3500 USD");
  assert.match(h.elements.get("btc-meta").textContent, /LIVE-VERIFIED/);
  assert.match(h.elements.get("btc-meta").textContent, /event age 1s/);
  assert.match(h.elements.get("btc-meta").textContent, /event .*received/);
});

test("stale Coinbase observations are never labelled live", async () => {
  const h = harness(async url => ({
    ...freshTrade("66000", url.includes("BTC-USD") ? "BTC-USD" : "ETH-USD"),
    live_verified: false, data_status: "stale_trade",
    freshness: { age_ms: 90000, max_age_ms: 30000 },
  }));
  await h.loadPrices();
  assert.match(h.elements.get("btc-meta").textContent, /STALE/);
  assert.doesNotMatch(h.elements.get("btc-meta").textContent, /LIVE-VERIFIED/);
});

test("failed Coinbase requests clear the previous price and show unavailable", async () => {
  const h = harness(async () => { throw new Error("upstream timeout"); });
  h.elements.get("btc-price").textContent = "old price";
  await h.loadPrices();
  assert.equal(h.elements.get("btc-price").textContent, "—");
  assert.match(h.elements.get("btc-meta").textContent, /UNAVAILABLE/);
  assert.match(h.elements.get("btc-meta").textContent, /upstream timeout/);
});

test("price refresh lock prevents overlapping provider requests", async () => {
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  let calls = 0;
  const h = harness(async url => { calls++; await pending; return freshTrade("100", url.includes("BTC-USD") ? "BTC-USD" : "ETH-USD"); });
  const first = h.loadPrices();
  await h.loadPrices();
  assert.equal(calls, 2);
  release();
  await first;
  assert.equal(h.context.pricesLoading, false);
});

test("top-100 section loads paginated aggregated market-cap rankings and labels source status", () => {
  assert.match(source, /\/api\/v1\/coins\/top-market-cap/);
  assert.match(source, /loadTopCoins\(\)/);
  assert.match(source, /if\(id==="top-coins"\)loadTopCoins\(\);/);
  assert.match(source, /AGGREGATED · NOT LIVE-VERIFIED/);
  assert.match(source, /No stale rankings are presented as current/);
  assert.match(html, /id="top-coins"/);
  assert.match(html, /Top 100 cryptocurrencies/);
  assert.match(source, /topCoinsPageSize=20/);
  assert.match(source, /data\.coins\.length<1\|\|data\.coins\.length>100/);
  assert.match(source, /coin\.change_24h_pct===null\|\|coin\.change_24h_pct===undefined/);
  assert.match(html, /id="top-coins-next"/);
  assert.match(html, /id="top-coin-rows"/);
  assert.match(html, /MARKET CAP · USD/);
  assert.match(source, /sourceCredit=data\.fallback_for/);
  assert.match(source, /Data provided by CoinLore/);
  assert.match(source, /Powered by CoinPaprika/);
  assert.match(source, /top-coins-source"\)\.innerHTML=sourceDescription/);
});


test("hourly research dashboard loads persisted hourly reports and labels freshness", () => {
  assert.ok(source.includes('const HOURLY_RESEARCH_URL="/api/v1/research/hourly/latest";'));
  assert.ok(source.includes('const HOURLY_HISTORY_URL="/api/v1/research/hourly/history";'));
  assert.match(source, /loadHourlyResearch\(\)/);
  assert.match(source, /if\(id==="hourly-research"\)loadHourlyResearch\(\);/);
  assert.match(source, /if\(\$\("research-refresh"\)\)\$\("research-refresh"\)\.addEventListener\("click",\(\)=>loadHourlyResearch\(true\)\)/);
  assert.match(source, /recent_trade_live_verified===true/);
  assert.match(source, /Candle data is historical/);
  assert.match(html, /id="hourly-research"/);
  assert.match(html, /id="research-generated-at"/);
  assert.match(html, /id="research-next-at"/);
  assert.match(html, /id="research-results"/);
  assert.match(html, /BTC · ETH · BNB · XRP · SOL/);
  assert.ok(cssForTest.includes(".research-grid"));
});

test("production startup guards the optional refresh button and chart defaults to Coinbase", () => {
  assert.match(source, /if\(\$\("research-refresh"\)\)\$\("research-refresh"\)\.addEventListener\("click",\(\)=>loadHourlyResearch\(true\)\)/);
  assert.doesNotMatch(source, /loadHealth\(\);loadHourlyResearch\(\);loadPrices\(\);loadTopCoins\(\);loadTop1000\(\);loadGlobalCoins\(\);loadExchangeSnapshots\(\);/);
  assert.match(source, /if\(id==="overview"\)\{loadHealth\(\);loadPrices\(\);\}/);
  assert.doesNotMatch(source, /setInterval\(/);
  assert.match(source, /if\(id==="chart"&&!chartLoading\)loadChart\(\);/);
  assert.match(source, /chartReloadRequested/);
  assert.match(source, /chartRequestId/);
  assert.match(source, /\/api\/v1\/candles\/coinbase\//);
  assert.match(source, /last bucket .*service received/);
  assert.match(source, /maxVolume/);
  assert.match(source, /fillText\("VOLUME"/);
  assert.match(html, /BITCOIN \/ USD · COINBASE/);
  assert.match(html, /ETHEREUM \/ USD · COINBASE/);
  assert.match(html, /Loading Coinbase candlestick data/);
  const referencedIds = [...source.matchAll(/\$\("([^"]+)"\)/g)].map(match => match[1]);
  const dynamicIds = ["coin-research-directory-rank-value"];
  const missingIds = [...new Set(referencedIds)].filter(id => !html.includes('id="' + id + '"') && !dynamicIds.includes(id));
  assert.ok(source.includes(dynamicIds[0]), "rank metric ID must be rendered dynamically by the research view");
  assert.deepEqual(missingIds, []);
});


test("Binance Futures research is a user-triggered read-only workspace with no automatic fetch", () => {
  assert.match(source, /function loadFuturesResearch\(\)/);
  assert.match(source, /\/api\/v1\/research\/binance-futures\//);
  assert.match(source, /function renderFuturesResearch\(report\)/);
  assert.match(source, /if\(\$\("futures-run"\)\)\$\("futures-run"\)\.addEventListener\("click",loadFuturesResearch\)/);
  assert.match(html, /id="futures-research"/);
  assert.match(html, /id="futures-symbol"/);
  assert.match(html, /id="futures-interval"/);
  assert.match(html, /id="futures-run"/);
  assert.match(source, /id:"futures-research"/);
  assert.match(html, /Read-only Binance USD-M Futures public data/);
  assert.match(html, /12 requests per 60 seconds shared across visitors/);
  assert.match(html, /not a buy\/sell signal/);
  assert.match(source, /section\.source_url/);
  assert.match(source, /section\.received_at/);
  assert.match(source, /section\.finality_reference/);
  assert.match(source, /section\.error\.upstream_status/);
  assert.match(source, /cache_age_seconds/);
  const openResource = source.match(/function openResource\(id\)\{([\s\S]*?)\n\}/)?.[1] || "";
  assert.doesNotMatch(openResource, /loadFuturesResearch\(/);
  assert.doesNotMatch(source, /setInterval\(/);
});


test("slow research requests use bounded per-request timeouts without adding polling", () => {
  assert.match(source, /async function get\(path,\{timeoutMs=15000\}=\{\}\)/);
  assert.match(source, /new AbortController\(\)/);
  assert.match(source, /clearTimeout\(timer\)/);
  assert.match(source, /timeoutMs:60000/);
  assert.match(source, /timeoutMs:90000/);
  assert.match(source, /timeoutMs:30000/);
  assert.match(source, /Recent history is unavailable in this process/);
  assert.doesNotMatch(source, /setInterval\(/);
});


test("Top 10,000 browser directory is removed while global catalogue search and profiles remain", () => {
  assert.doesNotMatch(source, /top-market-cap-10000|loadTop1000|top1000Data|top-1000|top-gainers|top-losers/);
  assert.doesNotMatch(html, /Top 10,000 cryptocurrencies|Browse Top 10,000 Coins|id="top-1000"/);
  assert.match(html, /id="global-search"/);
  assert.match(html, /id="markets"/);
  assert.match(html, /id="coin-search"/);
  assert.match(html, /id="global-coin-rows"/);
  assert.match(source, /async function loadGlobalCoins\(\)/);
  assert.match(source, /\/api\/v1\/coins\?/);
  assert.match(source, /function loadCoinResearch/);
  assert.match(html, /id="coin-research"/);
});

test("Global header search uses the global CoinLore catalogue, not a preloaded Top 10,000 snapshot", () => {
  assert.match(source, /async function loadGlobalSearchSuggestions/);
  assert.match(source, /\/api\/v1\/coins\?/);
  assert.match(source, /setTimeout\(\(\)=>loadGlobalSearchSuggestions\(term,requestId\),350\)/);
  assert.match(source, /data-search-coin-id/);
  assert.match(source, /openAssetResearchInNewTab\(coin\.dataset\.searchCoinId/);
  assert.match(source, /provider search capped at 20/);
  assert.doesNotMatch(source, /top1000Data\.filter/);
});

test("Three-timeframe BUY/SELL scenarios are source-gated, conditional and read-only", () => {
  assert.match(source, /function renderMarketSignalReport\(report\)/);
  assert.match(source, /function loadMarketSignal\(\)/);
  assert.match(source, /\/api\/v1\/analysis\/signal\//);
  assert.match(source, /renderSignalScenario\("BUY",scenarios\.bullish/);
  assert.match(source, /renderSignalScenario\("SELL",scenarios\.bearish/);
  assert.match(html, /id="market-signals"/);
  assert.match(html, /id="market-signal-symbol"/);
  assert.match(html, /id="market-signal-run"/);
  assert.match(html, /completed Binance Spot candles/);
  assert.match(html, /no orders or automated trading/);
  assert.match(html, /Data attribution: Binance Spot public market data/);
  assert.match(html, /Binance API Market Data Terms/);
  assert.match(html, /CC BY-NC-SA 4\.0/);
  assert.doesNotMatch(source, /placeOrder|createOrder/);
});

test("Generic API errors surface Retry-After from shared request budgets", () => {
  assert.match(source, /const retryAfter=Number\(r\.headers\.get\("Retry-After"\)\|\|detail\?\.retry_after_seconds\|\|detail\?\.retry_after\|\|body\.retry_after_seconds\|\|0\)/);
  assert.match(source, /Retry in "\+retryAfter\+" seconds\./);
  assert.match(source, /error\.retryAfter=retryAfter/);
});

test("cryptocurrency logos appear in all directories with resilient fallbacks", () => {
  assert.ok(source.includes("function coinLogo(coin)"));
  assert.ok(source.includes("assets.coincap.io/assets/icons/"));
  assert.ok(source.includes("cryptocurrency-icons@0.18.1/128/color/"));
  assert.ok(source.includes("data-generic"));
  assert.ok(source.split("coinLogo(coin)").length - 1 >= 2);
  assert.match(html, /metric-coin-logo/);
  assert.match(html, /Cryptocurrency logos are visual references only/);
  assert.ok(cssForTest.includes(".coin-logo-image"));
});


test("Global search results open individual coin research profiles", () => {
  assert.match(source, /function openAssetResearchInNewTab/);
  assert.match(source, /window\.open\(href,"_blank","noopener,noreferrer"\)/);
  assert.match(source, /openAssetResearchInNewTab\(row\.dataset\.coinId/);
  assert.match(source, /openAssetResearchInNewTab\(coin\.dataset\.searchCoinId/);
  assert.match(html, /Global Coin Search/);
  assert.doesNotMatch(html, /id="coin-research-prev"|id="coin-research-next"|top-1000/);
});

test("coin research renders provider arrays and extended supply metrics", () => {
  assert.match(source, /function researchArrayPreview/);
  assert.match(source, /coin-research-data-table/);
  assert.match(source, /Total supply/);
  assert.match(source, /Maximum supply/);
  assert.match(source, /1-hour change/);
  assert.match(source, /7-day change/);
  assert.match(source, /Provider search rank/);
  assert.match(source, /Provider-reported rank/);
  assert.match(source, /coin-research-directory-rank-value/);
});


test("coin directory opens profiles in a new tab and profiles render daily OHLCV candlesticks", () => {
  assert.match(source, /target="_blank" rel="noopener noreferrer"/);
  assert.match(html, /id="coin-research-candles"/);
  assert.match(html, /id="coin-research-chart-range"/);
  assert.match(source, /function drawCoinResearchCandles/);
  assert.match(source, /coinResearchHistorySection/);
  assert.match(source, /daily candles/);
  assert.match(source, /source timestamp/);
  assert.match(source, /maximumSignificantDigits:7/);
  assert.match(source, /coin-research-chart-range.*addEventListener\("change"/);
  assert.ok(cssForTest.includes(".coin-research-chart-wrap canvas"));
});


test("coin profile selections from directory and global search open a separate tab", () => {
  assert.match(source, /function openAssetResearchInNewTab/);
  assert.match(source, /window\.open\(href,"_blank","noopener,noreferrer"\)/);
  assert.match(source, /const openGlobalCoinRow=row=>openAssetResearchInNewTab\(row\.dataset\.coinId/);
  assert.match(source, /openAssetResearchInNewTab\(coin\.dataset\.searchCoinId/);
});


test("coin research flattens nested project metadata and links provider website fields safely", () => {
  assert.match(source, /function researchFlattenFields/);
  assert.match(source, /function researchFieldMarkup/);
  assert.match(source, /target="_blank" rel="noopener noreferrer"/);
  assert.match(source, /researchFlattenFields\(object\)/);
});


test("CoinLore MCP report adds support, resistance, benchmark correlation, forecast accuracy and linked news", () => {
  assert.match(source, /function renderCoinLoreMcpSection/);
  assert.match(source, /mcp_research/);
  assert.match(source, /Latest coin headlines/);
  assert.match(source, /support_resistance_daily/);
  assert.match(source, /support_resistance_weekly/);
  assert.match(source, /technical_analysis/);
  assert.match(source, /forecast_detail/);
  assert.match(source, /news_detail/);
  assert.match(source, /MCP tool coverage and unavailable parts/);
  assert.match(source, /CoinLore MCP source/);
  assert.match(source, /not verified by CoinLore/);
  assert.match(html, /read-only CoinLore MCP research/);
  assert.ok(cssForTest.includes(".coin-mcp-news-list"));
});


test("global asset directory uses keyless CoinLore search and honest search limits", () => {
  assert.match(source, /CoinLore keyless global asset catalogue/);
  assert.match(source, /data\.search_limited/);
  assert.match(source, /provider search capped at 20/);
  assert.doesNotMatch(source, /CoinGecko global asset catalogue/);
  assert.match(source, /class="global-coin-row" data-coin-id=/);
  assert.match(source, /globalCoinRows\.addEventListener\("click"/);
  assert.match(source, /globalCoinRows\.addEventListener\("keydown"/);
  assert.match(source, /openAssetResearchInNewTab\(row\.dataset\.coinId/);
  assert.ok(cssForTest.includes(".global-coin-row{cursor:pointer}"));
});


test("Top 100 provider credits use the distinct compliant attribution style", () => {
  assert.match(source, /class="provider-attribution"/);
  assert.match(source, /Powered by CoinPaprika/);
  assert.match(source, /Data provided by CoinLore/);
  assert.match(cssForTest, /\.provider-attribution\{font-size:13\.333px!important/);
});



test("homepage shows a compact five-market BUY SELL HOLD watchlist from the backend", () => {
  assert.match(html, /id="home-market-signals"/);
  assert.match(html, /id="home-market-signals-results"/);
  assert.match(html, /id="home-market-signals-status"/);
  assert.match(html, /id="home-market-signals-refresh"/);
  assert.match(source, /async function loadHomepageSignals\(force=false\)\{/);
  assert.match(source, /\/api\/v1\/analysis\/homepage-signals/);
  assert.match(source, /report\.report_type!=="homepage_multi_coin_signals"/);
  assert.match(source, /\["BUY","SELL","HOLD"\]/);
  assert.match(source, /item\.research_status==="conditional_scenario"&&item\.live_verified===true/);
  assert.match(source, /Directional result withheld because a fresh same-pair trade is not verified/);
  assert.match(source, /researchDate\(item\.source_timestamp\)/);
  assert.match(source, /if\(window\.location\.pathname===\"\/\"\)loadHomepageSignals\(\)/);
  assert.match(source, /loadHomepageSignals\(true\)/);
  assert.match(source, /HOMEPAGE_SIGNALS_REFRESH_MS=5\*60\*1000/);
  assert.match(source, /loadHomepageSignals\(\);\n\}/);
  assert.match(cssForTest, /\.home-market-signals-grid/);
  assert.match(cssForTest, /\.home-market-signal-badge\.buy/);
  assert.match(cssForTest, /\.home-market-signal-badge\.sell/);
  assert.match(cssForTest, /\.home-market-signal-badge\.hold/);
  assert.doesNotMatch(source, /setInterval\(/);
});


test("homepage signals render conditional trigger, invalidation, targets and activation rule", async () => {
  const start = source.indexOf("async function loadHomepageSignals(force=false){");
  const end = source.indexOf("\n}\n\nlet pricesLoading", start);
  assert.notEqual(start, -1, "homepage signal loader must exist");
  assert.notEqual(end, -1, "homepage signal loader must be complete");
  const loaderSource = source.slice(start, end + 2);
  const elements = new Map([
    ["home-market-signals-refresh", { disabled: false }],
    ["home-market-signals-status", { textContent: "" }],
    ["home-market-signals-results", { innerHTML: "" }],
    ["home-market-signals-note", { textContent: "" }],
  ]);
  const report = {
    report_type: "homepage_multi_coin_signals",
    status: "completed",
    generated_at: "2026-12-25T00:00:00Z",
    cache_status: "fresh",
    cache_ttl_seconds: 300,
    coverage: ["BTCUSDT", "ETHUSDT"],
    limitations: ["Research only."],
    results: [{
      symbol: "BTCUSDT", signal: "BUY", research_status: "conditional_scenario",
      price: 90000, quote_currency: "USDT", live_verified: true,
      source: "Binance Spot", source_timestamp: "2026-12-25T00:00:00Z",
      data_quality: { reasons: [] },
      scenario: {
        entry_reference_range: { low: 90350, high: 90650, trigger: 90500 },
        invalidation_level: 89000,
        targets: [92750, 95000],
        activation_condition: "A completed 4h candle closes above the reference trigger.",
      },
    }, {
      symbol: "ETHUSDT", signal: "HOLD", research_status: "no_opportunity",
      price: null, quote_currency: "USDT", live_verified: false,
      data_quality: { reasons: ["No eligible directional setup."] },
    }],
  };
  const context = {
    homepageSignalsLoading: false,
    homepageSignalsLoaded: false,
    homepageSignalsLoadedAt: 0,
    HOMEPAGE_SIGNALS_REFRESH_MS: 300000,
    homepageSignalsRefreshMs: 300000,
    Date,
    get: async () => report,
    $: id => elements.get(id),
    safe: value => String(value ?? ""),
    fmt: (value, quote) => value == null ? "—" : String(value) + " " + quote,
    researchDate: value => String(value),
  };
  const load = vm.runInNewContext("(" + loaderSource + ")", context);
  await load();
  const rendered = elements.get("home-market-signals-results").innerHTML;
  assert.match(rendered, /BUY/);
  assert.match(rendered, /CONDITIONAL BUY/);
  assert.match(rendered, /Conditional setup · not active/);
  assert.match(rendered, /Reference zone: 90350 USDT – 90650 USDT/);
  assert.match(rendered, /Trigger: 90500 USDT/);
  assert.match(rendered, /Invalidation: 89000 USDT/);
  assert.match(rendered, /Targets: 92750 USDT \/ 95000 USDT/);
  assert.match(rendered, /completed 4h candle closes above/);
  assert.match(rendered, /HOLD/);
  assert.match(elements.get("home-market-signals-status").textContent, /COMPLETED/);
  assert.match(elements.get("home-market-signals-note").textContent, /Research only/);
});


test("partial homepage signal response shortens the next home-entry refresh", async () => {
  const start = source.indexOf("async function loadHomepageSignals(force=false){");
  const end = source.indexOf("\n}\n\nlet pricesLoading", start);
  const loaderSource = source.slice(start, end + 2);
  const elements = new Map([
    ["home-market-signals-refresh", { disabled: false }],
    ["home-market-signals-status", { textContent: "" }],
    ["home-market-signals-results", { innerHTML: "" }],
    ["home-market-signals-note", { textContent: "" }],
  ]);
  const context = {
    homepageSignalsLoading: false, homepageSignalsLoaded: false,
    homepageSignalsLoadedAt: 0, HOMEPAGE_SIGNALS_REFRESH_MS: 300000,
    homepageSignalsRefreshMs: 300000, Date,
    get: async () => ({
      report_type: "homepage_multi_coin_signals", status: "partial",
      generated_at: "2026-12-25T00:00:00Z", cache_status: "fresh",
      cache_ttl_seconds: 60, coverage: ["BTCUSDT"],
      limitations: ["Partial source coverage."],
      results: [{ symbol: "BTCUSDT", signal: "HOLD", research_status: "unavailable",
        live_verified: false, price: null, quote_currency: "USDT",
        data_quality: { reasons: ["Provider unavailable."] } }],
    }),
    $: id => elements.get(id), safe: value => String(value ?? ""),
    fmt: (value, quote) => value == null ? "—" : String(value) + " " + quote,
    researchDate: value => String(value),
  };
  const load = vm.runInNewContext("(" + loaderSource + ")", context);
  await load();
  assert.equal(context.homepageSignalsRefreshMs, 60000);
  assert.match(elements.get("home-market-signals-status").textContent, /PARTIAL/);
});


test("manual homepage reload requests a rate-limited fresh scan", async () => {
  const start = source.indexOf("async function loadHomepageSignals(force=false){");
  const end = source.indexOf("\n}\n\nlet pricesLoading", start);
  const loaderSource = source.slice(start, end + 2);
  const requested = [];
  const elements = new Map([
    ["home-market-signals-refresh", { disabled: false }],
    ["home-market-signals-status", { textContent: "" }],
    ["home-market-signals-results", { innerHTML: "" }],
    ["home-market-signals-note", { textContent: "" }],
  ]);
  const context = {
    homepageSignalsLoading: false, homepageSignalsLoaded: true,
    homepageSignalsLoadedAt: Date.now(), HOMEPAGE_SIGNALS_REFRESH_MS: 300000,
    homepageSignalsRefreshMs: 300000, Date,
    get: async url => {
      requested.push(url);
      return {
        report_type: "homepage_multi_coin_signals", status: "completed",
        generated_at: "2026-12-25T00:00:00Z", cache_status: "fresh",
        cache_ttl_seconds: 300, coverage: [], limitations: [],
        results: [],
      };
    },
    $: id => elements.get(id), safe: value => String(value ?? ""),
    fmt: (value, quote) => value == null ? "—" : String(value) + " " + quote,
    researchDate: value => String(value),
  };
  const load = new Function("context", "with(context){ return (" + loaderSource + "); }")(context);
  await load(true);
  assert.deepEqual(requested, ["/api/v1/analysis/homepage-signals?force_refresh=true"]);
});
