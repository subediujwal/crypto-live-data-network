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
  const elements = new Map(["btc-price", "btc-meta", "eth-price", "eth-meta", "home-btc-price", "home-btc-status", "home-eth-price", "home-eth-status"].map(id => [id, { textContent: "" }]));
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


test("dark homepage dashboard renders only provider-backed prices and Top 100 movers", () => {
  assert.match(html, /id="app-home"[^>]*aria-label="Crypto market dashboard"/);
  assert.match(html, /id="home-btc-price"/);
  assert.match(html, /id="home-eth-price"/);
  assert.match(html, /id="home-market-leaders"/);
  assert.match(html, /id="home-gainers"/);
  assert.match(html, /id="home-losers"/);
  assert.match(html, /id="home-market-provenance"/);
  assert.match(html, /data-open-view="market-signals"/);
  assert.match(html, /data-open-view="chart"/);
  assert.match(source, /if\(!document\.body\.dataset\.view\)\{loadHealth\(\);loadPrices\(\);loadTopCoins\(\);\}/);
  assert.match(source, /renderHomeMarketBoard\(data\)/);
  assert.match(source, /24h movers are ranked only within this returned Top 100 dataset/);
  assert.match(source, /const stable=new Set\(\["USDT","USDC","DAI"/);
  assert.match(source, /\.sort\(\(a,b\)=>Number\(b\.change_24h_pct\)-Number\(a\.change_24h_pct\)\)/);
  assert.match(source, /\.sort\(\(a,b\)=>Number\(a\.change_24h_pct\)-Number\(b\.change_24h_pct\)\)/);
  assert.match(source, /homePrice\)homePrice\.textContent=fmt\(trade\.price,"USD"\)/);
  assert.match(source, /homeStatus\)homeStatus\.textContent=status/);
  assert.match(cssForTest, /body:not\(\[data-view\]\)\{--bg:#0b1019/);
  assert.match(cssForTest, /\.home-market-hero/);
  assert.match(cssForTest, /\.home-movers-grid/);
  assert.match(cssForTest, /@media\(max-width:760px\)[\s\S]*?\.home-live-strip\{grid-template-columns:repeat\(2/);
  assert.match(cssForTest, /\.mobile-bottom-nav button\.bottom-nav-active\{color:#91a8ff\}/);
});

test("home price cards mirror only the verified Coinbase response state", async () => {
  const h = harness(async url => freshTrade(url.includes("BTC-USD") ? "67500" : "3600", url.includes("BTC-USD") ? "BTC-USD" : "ETH-USD"));
  await h.loadPrices();
  assert.equal(h.elements.get("home-btc-price").textContent, "67500 USD");
  assert.equal(h.elements.get("home-eth-price").textContent, "3600 USD");
  assert.match(h.elements.get("home-btc-status").textContent, /LIVE-VERIFIED/);
  assert.match(h.elements.get("home-eth-status").textContent, /LIVE-VERIFIED/);
});

test("homepage does not hardcode market prices or claim global market cap", () => {
  const homeStart = html.indexOf('<section id="app-home"');
  const homeEnd = html.indexOf('\n<section class="hero"', homeStart);
  const home = html.slice(homeStart, homeEnd);
  assert.doesNotMatch(home, /\$[0-9]{2,}|[0-9]+\.[0-9]{2}%/);
  assert.doesNotMatch(home, /Global market cap|Total market capitalization/i);
  assert.match(home, /Aggregated rankings are not exchange-verified trades/);
  assert.match(home, /no automated trading or order execution/i);
});


test("homepage CoinPaprika slugs resolve to numeric CoinLore research IDs before opening profiles", () => {
  assert.match(source, /async function openHomeAssetResearch\(row\)/);
  assert.match(source, /if\(\/\^\\d\{1,20\}\$\/\.test\(providerId\)\)/);
  assert.match(source, /new URLSearchParams\(\{search:ticker,page:"1",limit:"20"\}\)/);
  assert.match(source, /String\(c\.symbol\|\|""\)\.toUpperCase\(\)===ticker/);
  assert.match(source, /tab\.location\.replace\("\/asset\/"\+encodeURIComponent\(exact\.id\)/);
  assert.match(source, /No matching CoinLore research profile was found/);
  assert.match(source, /tab\.close\(\)/);
});


test("homepage uses a dark responsive market-terminal shell without recoloring research views", () => {
  assert.match(cssForTest, /body:not\(\[data-view\]\) \.app-topbar\{[\s\S]*?background:#0b1019f2/);
  assert.match(cssForTest, /body:not\(\[data-view\]\) \.global-search-wrap\{[\s\S]*?background:#151d2a/);
  assert.match(cssForTest, /body:not\(\[data-view\]\) \.home-live-card\{[\s\S]*?border-radius:15px/);
  assert.match(cssForTest, /body:not\(\[data-view\]\) \.home-movers-grid/);
  assert.match(cssForTest, /@media\(max-width:760px\)[\s\S]*?body:not\(\[data-view\]\) \.home-movers-grid\{grid-template-columns:1fr/);
  assert.match(cssForTest, /@media\(max-width:380px\)/);
  assert.match(cssForTest, /body\[data-view\] main>\.section/);
});


test("homepage treats missing 24h changes as unavailable and excludes them from movers", () => {
  const boardStart = source.indexOf("function renderHomeMarketBoard(data){");
  const boardEnd = source.indexOf("\nasync function loadTopCoins", boardStart);
  assert.notEqual(boardStart, -1);
  assert.notEqual(boardEnd, -1);
  const boardSource = source.slice(boardStart, boardEnd);
  const ids = ["home-market-leaders", "home-gainers", "home-losers", "home-market-status", "home-market-updated", "home-movers-updated", "home-market-provenance"];
  const elements = new Map(ids.map(id => [id, { innerHTML: "", textContent: "" }]));
  const context = {
    $: id => elements.get(id),
    safe: value => String(value ?? "").replace(/[<>&"]/g, ""),
    coinLogo: () => "",
    fmt: value => String(value),
    Date,
    Number,
    String,
    Set,
  };
  const render = vm.runInNewContext("(" + boardSource + ")", context);
  render({ source: "CoinPaprika", received_at: "2026-12-25T10:00:00Z", coins: [
    { id: "bitcoin", name: "Bitcoin", symbol: "BTC", price_usd: 90000, change_24h_pct: null, market_cap_rank: 1 },
    { id: "alpha", name: "Alpha", symbol: "ALP", price_usd: 2, change_24h_pct: 2, market_cap_rank: 50 },
    { id: "beta", name: "Beta", symbol: "BET", price_usd: 1, change_24h_pct: -3, market_cap_rank: 60 },
    { id: "tether", name: "Tether", symbol: "USDT", price_usd: 1, change_24h_pct: 0.1, market_cap_rank: 3 },
    { id: "missing-price", name: "Missing Price", symbol: "MISS", price_usd: null, change_24h_pct: 4, market_cap_rank: 70 },
  ] });
  assert.match(elements.get("home-market-leaders").innerHTML, /Bitcoin/);
  assert.match(elements.get("home-market-leaders").innerHTML, /—/);
  assert.doesNotMatch(elements.get("home-market-leaders").innerHTML, /0\.00%/);
  assert.match(elements.get("home-gainers").innerHTML, /ALP/);
  assert.doesNotMatch(elements.get("home-gainers").innerHTML, /BTC|USDT|MISS/);
  assert.match(elements.get("home-losers").innerHTML, /BET/);
  assert.doesNotMatch(elements.get("home-losers").innerHTML, /BTC|USDT|MISS/);
});


const analysisHelpersStart = source.indexOf("function analysisNumber(");
const analysisHelpersEnd = source.indexOf("\nasync function loadAnalysis()", analysisHelpersStart);
assert.notEqual(analysisHelpersStart, -1, "safe analysis display helpers must exist");
assert.notEqual(analysisHelpersEnd, -1, "analysis display helpers must be complete");
const analysisHelpersSource = source.slice(analysisHelpersStart, analysisHelpersEnd);
const analysisDisplay = vm.runInNewContext(
  "(function(){" + analysisHelpersSource + ";return {analysisIndicatorRows,analysisMetadataText,analysisErrorState};})()"
);

test("Technical Analysis exposes its own symbol/timeframe controls and source freshness", () => {
  assert.match(html, /id="analysis-symbol"/);
  assert.match(html, /id="analysis-interval"/);
  assert.match(html, /id="analysis-status"/);
  assert.match(source, /\$\("analysis-symbol"\)/);
  assert.match(source, /\$\("analysis-interval"\)/);
  assert.match(source, /analysisMetadataText\(data\)/);
  assert.match(source, /latest completed close/);
  assert.match(source, /Binance server-time verified/);
  assert.doesNotMatch(source, /a\.rsi_14\.toFixed/);
  assert.match(cssForTest, /\.analysis-controls/);
  assert.match(cssForTest, /\.analysis-status/);
});

test("Technical Analysis renders missing indicators as unavailable rather than throwing", () => {
  const rows = analysisDisplay.analysisIndicatorRows({
    latest_close: 123.45, rsi_14: null, macd: "not-a-number", trend: null,
    bollinger_20: null, momentum_pct: null, support_levels: [],
    resistance_levels: [], breakout: undefined, market_structure: null,
  });
  const values = Object.fromEntries(Array.from(rows, ([key, value]) => [key, value]));
  assert.equal(values["LATEST CLOSE"], "123.45");
  assert.equal(values["RSI · 14"], "—");
  assert.equal(values["MACD"], "—");
  assert.equal(values["TREND"], "—");
  assert.equal(values["BB · LOWER"], "—");
  assert.equal(values["MOMENTUM · 5"], "—");
  assert.equal(values["SUPPORT"], "—");
  assert.equal(values["BREAKOUT"], "—");
});

test("Technical Analysis provenance reports Binance clock, source/receipt age and cache state", () => {
  const metadata = analysisDisplay.analysisMetadataText({
    source: "Binance Spot REST API", symbol: "BTCUSDT", timeframe: "1h",
    freshness: { status: "fresh", source_age_ms: 900, receipt_age_ms: 1200 },
    latest_completed_candle_close_time: "2026-12-25T12:00:00.000Z",
    completion_time_reference: "exchange_server_time", candle_continuity: "verified",
    completion_time_timestamp: "2026-12-25T12:00:01.000Z",
    received_at: "2026-12-25T12:00:00.100Z",
    candle_cache_status: "cached", candle_cache_age_seconds: 4.5,
    completed_candles: 99,
  });
  assert.match(metadata, /Binance Spot REST API/);
  assert.match(metadata, /FRESH/);
  assert.match(metadata, /server-time verified/);
  assert.match(metadata, /continuity verified/);
  assert.match(metadata, /source age 0\.9 s/);
  assert.match(metadata, /receipt age 1\.2 s/);
  assert.match(metadata, /cached \(4\.500 s\)/);
});


test("Technical Analysis distinguishes stale, restricted, rate-limited and unavailable states", () => {
  assert.equal(analysisDisplay.analysisErrorState({ message: "latest completed candle is stale", status: 502 }), "STALE");
  assert.equal(analysisDisplay.analysisErrorState({ message: "Binance restricted", status: 451 }), "RESTRICTED");
  assert.equal(analysisDisplay.analysisErrorState({ message: "Too many requests", status: 429 }), "RATE LIMITED");
  assert.equal(analysisDisplay.analysisErrorState({ message: "Upstream unavailable", status: 503, retryAfter: 30 }), "RATE LIMITED");
  assert.equal(analysisDisplay.analysisErrorState({ message: "Candle gap detected", status: 502 }), "UNAVAILABLE");
});


test("Hourly Research reads persisted archive and shows honest venue, finality and stale states", () => {
  assert.match(source, /HOURLY_RESEARCH_URL/);
  assert.match(source, /force=true/);
  assert.match(source, /github_actions_scheduled/);
  assert.match(source, /LAST SUCCESSFUL REPORT · STALE/);
  assert.match(source, /latest_completed_candle_close_time/);
  assert.match(source, /candle_continuity/);
  assert.match(source, /researchAge\(candles\.source_age_ms\)/);
  assert.match(source, /Bybit fallback used/);
  assert.match(source, /run\.sources/);
  assert.match(source, /run\.fallback_used/);
  assert.match(source, /symbols_partial/);
  assert.match(source, /partial windows/);
  assert.doesNotMatch(source, /Latest Binance trade observation/);
  assert.doesNotMatch(source, /Binance Spot · /);
  assert.match(html, /Check latest report/);
  assert.match(html, /hourly schedule/i);
});

test("Hourly Research age formatter uses readable units and preserves future-clock signal", () => {
  const start = source.indexOf("function researchAge(");
  const end = source.indexOf("\nfunction renderHourlyResearch", start);
  assert.ok(start >= 0 && end > start);
  const context = {};
  vm.runInNewContext(source.slice(start, end) + "\nglobalThis.researchAge = researchAge;", context);
  assert.equal(context.researchAge(900), "900 ms");
  assert.equal(context.researchAge(1200), "1.2 s");
  assert.equal(context.researchAge(60000), "1.0 min");
  assert.equal(context.researchAge(-1500), "1.5 s (future)");
});
