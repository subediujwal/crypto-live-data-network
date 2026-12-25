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


test("homepage process status refreshes while visible and never claims provider connectivity", () => {
  assert.match(source, /function startHomeHealthRefresh\(\)/);
  assert.match(source, /window\.setInterval\([\s\S]*?30000/);
  assert.match(source, /document\.visibilityState==="visible"/);
  assert.match(source, /provider connectivity not checked/);
  assert.match(source, /This is not a live exchange connectivity check/);
  assert.match(html, /PROCESS CHECK/);
  assert.doesNotMatch(html, /SOURCE CHECK/);
});

test("hourly research UI describes on-demand cached reports rather than a schedule", () => {
  const start = html.indexOf('id="hourly-research"');
  const end = html.indexOf('id="overview"', start);
  const section = html.slice(start, end);
  assert.match(section, /ON-DEMAND RESEARCH/);
  assert.match(section, /Reload latest report/);
  assert.match(section, /On demand · no automatic schedule/);
  assert.doesNotMatch(section, /scheduled report|scheduled run|automatic research|hourly target/i);
  const renderStart = source.indexOf("function renderHourlyResearch(report){");
  const renderEnd = source.indexOf("\nasync function loadHourlyResearch", renderStart);
  const renderer = source.slice(renderStart, renderEnd);
  assert.match(renderer, /cache_status/);
  assert.match(renderer, /no automatic schedule is running/);
  assert.doesNotMatch(renderer, /SCHEDULE DELAYED|scheduled research|hourly schedule appears overdue/i);
});


test("Technical Analysis renders null and non-finite indicators as unavailable instead of crashing", async () => {
  const start = source.indexOf("async function loadAnalysis(){");
  const end = source.indexOf("\n\nfunction researchObject", start);
  assert.notEqual(start, -1);
  assert.notEqual(end, -1);
  const functionSource = source.slice(start, end);
  const elements = new Map([
    ["analysis-result", { innerHTML: "" }],
    ["chart-symbol", { value: "BTCUSDT" }],
    ["chart-interval", { value: "1h" }],
  ]);
  const context = {
    $: id => elements.get(id),
    get: async () => ({ analysis: {
      rsi_14: null, macd: NaN, macd_signal: undefined, ema_20: null,
      atr_14: null, trend: null, bollinger_20: null, momentum_pct: null,
      realized_volatility_pct_per_candle: null, support_levels: null,
      resistance_levels: null, breakout: null, market_structure: null,
    }}),
    numFmt: value => value === null || value === undefined || value === "" ? "—" : String(value),
    indicatorFmt: (value, digits=2, suffix="") => value === null || value === undefined || value === "" || !Number.isFinite(Number(value)) ? "—" : Number(value).toFixed(digits)+suffix,
    safe: value => String(value ?? "").replace(/[<>&"]/g, ""),
    encodeURIComponent,
    Number,
    String,
  };
  const loadAnalysis = vm.runInNewContext("(" + functionSource + ")", context);
  await loadAnalysis();
  const output = elements.get("analysis-result").innerHTML;
  assert.match(output, /RSI · 14/);
  assert.match(output, /MACD SIGNAL/);
  assert.match(output, /MARKET STRUCTURE/);
  assert.doesNotMatch(output, /Analysis unavailable/);
  assert.equal((output.match(/—/g)||[]).length, 14);
});

test("numeric formatters preserve valid zero and reject null, booleans, NaN and infinity", () => {
  const start = source.indexOf("const numFmt =");
  const end = source.indexOf("\nconst safe", start);
  assert.notEqual(start, -1);
  assert.notEqual(end, -1);
  const declarations = source.slice(start, end);
  const formatters = vm.runInNewContext("(()=>{" + declarations + "; return {numFmt,indicatorFmt};})()");
  assert.equal(formatters.numFmt(null), "—");
  assert.equal(formatters.numFmt(undefined), "—");
  assert.equal(formatters.numFmt(0), "0");
  assert.equal(formatters.indicatorFmt(null), "—");
  assert.equal(formatters.indicatorFmt(false), "—");
  assert.equal(formatters.indicatorFmt(NaN), "—");
  assert.equal(formatters.indicatorFmt(Infinity), "—");
  assert.equal(formatters.indicatorFmt(0, 2), "0.00");
  assert.equal(formatters.indicatorFmt(1.25, 2, "%"), "1.25%");
  assert.doesNotMatch(source, /a\.rsi_14\.toFixed|a\.macd\.toFixed|a\.atr_14\.toFixed/);
});


test("hourly research renders null indicators as unavailable rather than zero", () => {
  const helperStart = source.indexOf("const finiteNumber =");
  const helperEnd = source.indexOf(";\nconst safe", helperStart) + 1;
  assert.notEqual(helperStart, -1);
  assert.ok(helperEnd > helperStart);
  const finiteNumber = vm.runInNewContext("(()=>{" + source.slice(helperStart, helperEnd) + "; return finiteNumber;})()");
  assert.ok(Number.isNaN(finiteNumber(null)));
  assert.ok(Number.isNaN(finiteNumber(undefined)));
  assert.equal(finiteNumber(0), 0);

  const start = source.indexOf("function renderHourlyResearch(report){");
  const end = source.indexOf("\nasync function loadHourlyResearch", start);
  const renderSource = source.slice(start, end);
  const ids = ["research-generated-at","research-next-at","research-status","research-message","research-results","research-provenance"];
  const elements = new Map(ids.map(id => [id, { textContent: "", innerHTML: "" }]));
  const context = {
    $: id => elements.get(id),
    Date, Number, Array, String, finiteNumber,
    researchDate: value => value ? new Date(value).toLocaleString() : "Timestamp unavailable",
    safe: value => String(value ?? "").replace(/[<>&"]/g, ""),
    fmt: value => value == null ? "—" : String(value),
  };
  const render = vm.runInNewContext("(" + renderSource + ")", context);
  render({
    generated_at: new Date().toISOString(),
    status: "completed",
    reports: [{
      request: { symbol: "BTCUSDT", timeframe: "1h" },
      technical_analysis: { rsi_14: null, momentum_pct: { "20_candles": null } },
      data_quality: { recent_trade_live_verified: false },
      market_observation: null,
      candle_window: {},
    }],
    coverage: ["BTCUSDT"], errors: [], cache_status: "cached", cache_age_seconds: 10,
    requested_candles: 100, limitations: [],
  });
  const output = elements.get("research-results").innerHTML;
  assert.match(output, /RSI · 14<\/span><b>—<\/b>/);
  assert.match(output, /20-CANDLE MOMENTUM<\/span><b class=/);
  assert.doesNotMatch(output, /0\.0%|0\.0/);
});


test("hourly cached report with missing cache age does not display zero seconds", () => {
  const helperStart = source.indexOf("const finiteNumber =");
  const helperEnd = source.indexOf(";\\nconst safe", helperStart) + 1;
  const finiteNumber = vm.runInNewContext("(()=>{" + source.slice(helperStart, helperEnd) + "; return finiteNumber;})()");
  const start = source.indexOf("function renderHourlyResearch(report){");
  const end = source.indexOf("\\nasync function loadHourlyResearch", start);
  const renderSource = source.slice(start, end);
  const ids = ["research-generated-at","research-next-at","research-status","research-message","research-results","research-provenance"];
  const elements = new Map(ids.map(id => [id, { textContent: "", innerHTML: "" }]));
  const context = {
    $: id => elements.get(id), Date, Number, Array, String, finiteNumber,
    researchDate: value => value ? new Date(value).toLocaleString() : "Timestamp unavailable",
    safe: value => String(value ?? "").replace(/[<>&"]/g, ""),
    fmt: value => value == null ? "—" : String(value),
  };
  const render = vm.runInNewContext("(" + renderSource + ")", context);
  render({generated_at:new Date().toISOString(),status:"completed",reports:[],coverage:[],errors:[],cache_status:"cached",cache_age_seconds:null,limitations:[]});
  assert.match(elements.get("research-status").textContent,/server cache age unavailable/);
  assert.doesNotMatch(elements.get("research-status").textContent,/server cache 0s/);
});
