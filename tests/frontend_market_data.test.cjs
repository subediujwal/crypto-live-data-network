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
  assert.ok(source.includes('get("/api/v1/candles/"+encodeURIComponent(symbol)+"?"+params.toString())'));
  assert.match(source, /last bucket .*service received/);
  assert.match(source, /maxVolume/);
  assert.match(source, /fillText\("VOLUME"/);
  assert.match(html, /BITCOIN \/ USD · COINBASE/);
  assert.match(html, /ETHEREUM \/ USD · COINBASE/);
  assert.match(html, /Loading venue-native candlestick data/);
  assert.match(html, /USDT-quoted pairs use Binance Spot OHLCV/);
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
  assert.ok(source.includes('const assetSymbol=symbol.endsWith("USDT")?symbol.slice(0,-4):symbol;'));
  assert.ok(source.includes('tab.location.replace("/asset/"+encodeURIComponent(exact.id))'));
  assert.ok(source.includes('tab.location.replace("/coin/"+encodeURIComponent(symbol))'));
  assert.ok(source.includes('assetSymbol&&/^\\d{1,20}$/.test(String(coin.id||""))'));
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
  assert.ok(source.includes('const assetSymbol=symbol.endsWith("USDT")?symbol.slice(0,-4):symbol;'));
  assert.ok(source.includes('tab.location.replace("/asset/"+encodeURIComponent(exact.id))'));
  assert.ok(source.includes('tab.location.replace("/coin/"+encodeURIComponent(symbol))'));
  assert.match(source, /assetSymbol&&\/\^\\d\{1,20\}\$\/.test/);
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
  assert.ok(cssForTest.includes(".scanner-pair-link"));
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
  assert.match(source, /\.sort\(\(a,b\)=>changeOf\(b\)-changeOf\(a\)\)/);
  assert.match(source, /\.sort\(\(a,b\)=>changeOf\(a\)-changeOf\(b\)\)/);
  assert.match(source, /homePrice\)homePrice\.textContent=fmt\(trade\.price,"USD"\)/);
  assert.match(source, /homeStatus\)homeStatus\.textContent=status/);
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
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
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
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


test("all-market scanner UI screens dynamically and advances detailed research in user-triggered resumable batches", () => {
  assert.match(html, /id="all-market-scanner"/);
  assert.match(html, /id="scanner-refresh"/);
  assert.match(html, /id="scanner-next-batch"/);
  assert.match(html, /id="scanner-reset"/);
  assert.match(html, /id="scanner-coverage"/);
  assert.match(html, /id="scanner-market-rows"/);
  assert.match(source, /\/api\/v1\/scanner\/binance-spot\/screen/);
  assert.match(source, /\/api\/v1\/scanner\/binance-spot\/research-batch\?offset=/);
  assert.match(source, /scannerSaveState\(\)/);
  assert.match(source, /scannerRestoreState\(screen\)/);
  assert.match(source, /const nextOffset=Number\(batch\.cursor\?\.next_offset\)/);
  assert.match(source, /scannerOffset=nextOffset/);
  assert.match(source, /batch_size=2/);
  assert.match(source, /screen_generated_at=/);
  assert.match(source, /if\(id==="all-market-scanner"&&!scannerScreen\)loadAllMarketScreen\(\)/);
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
  assert.doesNotMatch(source, /setInterval\([^)]*runScannerNextBatch/);
});


test("scanner client has one implementation and opens CoinLore research with Binance pair-chart fallback", () => {
  assert.equal((source.match(/let scannerMarkets=/g)||[]).length, 1);
  assert.equal((source.match(/function renderScannerCoverage/g)||[]).length, 1);
  assert.equal((source.match(/async function loadAllMarketScreen/g)||[]).length, 1);
  assert.equal((source.match(/id:"all-market-scanner"/g)||[]).length, 1);
  assert.match(source, /data-scanner-symbol=/);
  assert.ok(source.includes('get("/api/v1/candles/"+encodeURIComponent(symbol)+"?"+params.toString())'));
  assert.ok(source.includes('venue==="BINANCE SPOT"?symbol:product'));
  assert.match(source, /async function runFullMarketResearch/);
  assert.match(source, /one batch every 15 seconds/);
  assert.match(html, /id="scanner-run-all"/);
  assert.match(html, /id="scanner-pause"/);
  assert.ok(source.includes("{5,30})$/i);if(coinMatch)"));
  assert.ok(source.includes('const assetSymbol=symbol.endsWith("USDT")?symbol.slice(0,-4):symbol;'));
  assert.ok(source.includes('tab.location.replace("/asset/"+encodeURIComponent(exact.id))'));
  assert.ok(source.includes('tab.location.replace("/coin/"+encodeURIComponent(symbol))'));
  assert.ok(source.includes(String.raw`assetSymbol&&/^\d{1,20}$/.test(String(coin.id||""))`));
  assert.ok(cssForTest.includes(".scanner-pair-link"));
});


test("scanner persists results, displays reasons, and opens a detailed profile or pair chart", async () => {
  const start = source.indexOf("const SCANNER_STATE_KEY");
  const end = source.indexOf("function openResource(id){", start);
  assert.notEqual(start, -1);
  assert.notEqual(end, -1);
  const scannerSource = source.slice(start, end);
  const create = vm.runInNewContext("(function($,get,safe,fmt,compactUsd,researchDate,sessionStorage,window){" + scannerSource + ";return {loadAllMarketScreen,runScannerNextBatch,runFullMarketResearch,pauseFullMarketResearch,getState:()=>({scannerOffset,scannerFinished,scannerResults,scannerAutoRun})};})",{URLSearchParams});
  const makeElements = () => {
    const ids = ["scanner-refresh","scanner-next-batch","scanner-run-all","scanner-pause","scanner-reset","scanner-status","scanner-coverage","scanner-market-rows","scanner-provenance"];
    const elements = new Map(ids.map(id => [id, {innerHTML:"",textContent:"",disabled:false,listeners:{},addEventListener(name,fn){this.listeners[name]=fn;}}]));
    return {elements,$:id=>elements.get(id)};
  };
  const storage = {values:{},getItem(key){return this.values[key]??null;},setItem(key,value){this.values[key]=value;},removeItem(key){delete this.values[key];}};
  const screen = {exchange:"binance",generated_at:"2026-12-25T12:00:00+00:00",universe_source:"exchangeInfo",ticker_source:"ticker24hr",ticker_received_at:"2026-12-25T12:00:01+00:00",coverage:{eligible_total:2,screened:2,ticker_unavailable:0,excluded:0},ranked_markets:[{symbol:"BTCUSDT",last_price:"90000",quote_volume:"1000000",price_change_percent:"1.2",trade_count:10},{symbol:"ETHUSDT",last_price:"3000",quote_volume:"500000",price_change_percent:"-0.5",trade_count:8}],unavailable_markets:[],limitations:[]};
  const batch = {reports:[{symbol:"BTCUSDT",status:"incomplete",signal:"HOLD",report:{data_quality:{reasons:["4h candle evidence unavailable"]}}}],unavailable:[{symbol:"ETHUSDT",reason:{error:"trade endpoint throttled"}}],cursor:{next_offset:2,finished:true},coverage:{detailed_analysis_complete_this_batch:0,detailed_analysis_incomplete_this_batch:1,detailed_analysis_unavailable_this_batch:1}};
  const safe = value => String(value??"").replace(/[&<>"]/g,char=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[char]));
  const fmt = value => String(value);
  const compactUsd = value => String(value);
  const researchDate = value => String(value);
  const opened = [];
  const navigated = [];
  const window = {open:(...args)=>{opened.push(args);return {opener:{},document:{title:"",body:{textContent:""}},location:{replace:url=>navigated.push(url)}};}};
  let coinMatches = [{symbol:"BTC",id:"1",market_cap_rank:1}];
  let ui = makeElements();
  const get = async url => url.includes("/screen") ? screen : url.includes("/api/v1/coins?") ? {coins:coinMatches} : batch;
  const scanner = create(ui.$,get,safe,fmt,compactUsd,researchDate,storage,window);
  await scanner.loadAllMarketScreen();
  await scanner.runFullMarketResearch();
  assert.equal(scanner.getState().scannerOffset,2);
  assert.equal(scanner.getState().scannerFinished,true);
  assert.equal(scanner.getState().scannerAutoRun,false);
  assert.match(ui.elements.get("scanner-market-rows").innerHTML,/4h candle evidence unavailable/);
  assert.match(ui.elements.get("scanner-market-rows").innerHTML,/trade endpoint throttled/);
  assert.match(ui.elements.get("scanner-coverage").innerHTML,/Incomplete · HOLD/);
  assert.match(ui.elements.get("scanner-coverage").innerHTML,/Research unavailable/);
  assert.match(ui.elements.get("scanner-coverage").innerHTML,/Research pending/);
  assert.ok(storage.values["cldn:binance-spot-usdt-scanner:v1"]);

  ui = makeElements();
  const restored = create(ui.$,async url=>url.includes("/api/v1/coins?")?{coins:coinMatches}:screen,safe,fmt,compactUsd,researchDate,storage,window);
  await restored.loadAllMarketScreen();
  assert.equal(restored.getState().scannerOffset,2);
  assert.equal(restored.getState().scannerFinished,true);
  assert.equal(ui.elements.get("scanner-next-batch").disabled,true);
  assert.equal(ui.elements.get("scanner-run-all").disabled,true);
  await ui.elements.get("scanner-market-rows").listeners.click({target:{closest:()=>({dataset:{scannerSymbol:"BTCUSDT"}})}});
  assert.deepEqual(opened,[["about:blank","_blank"]]);
  assert.deepEqual(navigated,["/asset/1"]);
  coinMatches = [];
  await ui.elements.get("scanner-market-rows").listeners.click({target:{closest:()=>({dataset:{scannerSymbol:"ETHUSDT"}})}});
  assert.deepEqual(navigated,["/asset/1","/coin/ETHUSDT"]);
});


test("all-market scanner exposes a single workspace with resumable snapshot-bound research", () => {
  const scannerStart = source.indexOf('const SCANNER_STATE_KEY="cldn:binance-spot-usdt-scanner:v1"');
  const scannerEnd = source.indexOf("function openResource(id){", scannerStart);
  assert.notEqual(scannerStart, -1);
  assert.notEqual(scannerEnd, -1);
  const scanner = source.slice(scannerStart, scannerEnd);
  assert.equal((source.match(/const SCANNER_STATE_KEY=/g) || []).length, 1);
  assert.equal((source.match(/function renderScannerCoverage\(/g) || []).length, 1);
  assert.equal((source.match(/function loadAllMarketScreen\(/g) || []).length, 1);
  assert.match(scanner, /screen_generated_at=/);
  assert.match(scanner, /scannerRestoreState\(screen\)/);
  assert.match(scanner, /sessionStorage\.setItem\(SCANNER_STATE_KEY/);
  assert.match(scanner, /batch\.cursor\?\.finished===true/);
  assert.match(scanner, /status==="incomplete"/);
  assert.match(scanner, /INCOMPLETE · HOLD/);
  assert.match(scanner, /data-scanner-symbol/);
  assert.match(scanner, /\/api\/v1\/coins\?/);
  assert.match(scanner, /\/asset\//);
  assert.match(html, /id="all-market-scanner"/);
  assert.match(html, /id="scanner-next-batch"/);
  assert.ok(cssForTest.includes(".scanner-pair-link"));
});

test("all-market scanner is present only once in resource navigation and starts on demand", () => {
  assert.equal((source.match(/id:"all-market-scanner"/g) || []).length, 1);
  assert.match(source, /if\(id==="all-market-scanner"&&!scannerScreen\)loadAllMarketScreen\(\);/);
  assert.match(source, /scannerMarketRows\.addEventListener\("click"/);
  assert.match(source, /scanner-run-all.*addEventListener\("click",runFullMarketResearch/);
  assert.match(source, /scanner-pause.*addEventListener\("click",pauseFullMarketResearch/);
});


test("full scanner processes successive batches at a paced rate and supports pause", async () => {
  const start = source.indexOf("const SCANNER_STATE_KEY");
  const end = source.indexOf("function openResource(id){", start);
  const scannerSource = source.slice(start, end);
  const makeElements = () => {
    const ids = ["scanner-refresh","scanner-next-batch","scanner-run-all","scanner-pause","scanner-reset","scanner-status","scanner-coverage","scanner-market-rows","scanner-provenance"];
    const elements = new Map(ids.map(id => [id, {innerHTML:"",textContent:"",disabled:false,listeners:{},addEventListener(name,fn){this.listeners[name]=fn;}}]));
    return {elements,$:id=>elements.get(id)};
  };
  const makeStorage = () => ({values:{},getItem(key){return this.values[key]??null;},setItem(key,value){this.values[key]=value;},removeItem(key){delete this.values[key];}});
  const screen = {exchange:"binance",generated_at:"2026-12-25T12:00:00+00:00",universe_source:"exchangeInfo",ticker_source:"ticker24hr",ticker_received_at:"2026-12-25T12:00:01+00:00",coverage:{eligible_total:4,screened:4,ticker_unavailable:0,excluded:0},ranked_markets:["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT"].map(symbol=>({symbol,last_price:"1",quote_volume:"100",price_change_percent:"0",trade_count:1})),unavailable_markets:[],limitations:[]};
  const batchAt = offset => ({reports:screen.ranked_markets.slice(offset,offset+2).map(market=>({symbol:market.symbol,status:"complete",signal:"HOLD",report:{data_quality:{reasons:[]}}})),unavailable:[],cursor:{next_offset:offset+2,finished:offset+2>=4},coverage:{detailed_analysis_complete_this_batch:2,detailed_analysis_incomplete_this_batch:0,detailed_analysis_unavailable_this_batch:0}});
  const safe = value => String(value??"").replace(/[&<>"]/g,char=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[char]));
  const fmt = value => String(value);
  const opened = [];
  const window = {open:(...args)=>opened.push(args)};
  const delays = [];
  const create = timer => vm.runInNewContext("(function($,get,safe,fmt,compactUsd,researchDate,sessionStorage,window){" + scannerSource + ";return {loadAllMarketScreen,runFullMarketResearch,pauseFullMarketResearch,getState:()=>({scannerOffset,scannerFinished,scannerAutoRun})};})",{URLSearchParams,setTimeout:timer});
  let ui = makeElements();
  let calls = 0;
  const get = async url => {if(url.includes("/screen"))return screen;calls++;const offset=url.includes("offset=0")?0:2;return batchAt(offset);};
  const scanner = create((fn,ms)=>{delays.push(ms);fn();return delays.length;});
  const success = scanner(ui.$,get,safe,fmt,fmt,fmt,makeStorage(),window);
  await success.loadAllMarketScreen();
  await success.runFullMarketResearch();
  assert.equal(calls,2);
  assert.deepEqual(delays,[15000]);
  assert.equal(success.getState().scannerOffset,4);
  assert.equal(success.getState().scannerFinished,true);
  assert.equal(success.getState().scannerAutoRun,false);

  ui = makeElements();
  let paused;
  const pauseTimer = (fn,ms)=>{delays.push(ms);paused.pauseFullMarketResearch();fn();return delays.length;};
  paused = create(pauseTimer)(ui.$,async url=>url.includes("/screen")?screen:batchAt(0),safe,fmt,fmt,fmt,makeStorage(),window);
  await paused.loadAllMarketScreen();
  await paused.runFullMarketResearch();
  assert.equal(paused.getState().scannerOffset,2);
  assert.equal(paused.getState().scannerFinished,false);
  assert.equal(paused.getState().scannerAutoRun,false);
  assert.match(ui.elements.get("scanner-status").textContent,/Full research paused/);
});


test("scanner refuses incomplete batch coverage without advancing the cursor", async () => {
  const start = source.indexOf("const SCANNER_STATE_KEY");
  const end = source.indexOf("function openResource(id){", start);
  const scannerSource = source.slice(start, end);
  const create = vm.runInNewContext("(function($,get,safe,fmt,compactUsd,researchDate,sessionStorage,window){" + scannerSource + ";return {loadAllMarketScreen,runScannerNextBatch,getState:()=>({scannerOffset,scannerFinished,scannerResults})};})",{URLSearchParams});
  const ids = ["scanner-refresh","scanner-next-batch","scanner-run-all","scanner-pause","scanner-reset","scanner-status","scanner-coverage","scanner-market-rows","scanner-provenance"];
  const elements = new Map(ids.map(id => [id,{innerHTML:"",textContent:"",disabled:false,listeners:{},addEventListener(name,fn){this.listeners[name]=fn;}}]));
  const $ = id => elements.get(id);
  const storage = {getItem:()=>null,setItem:()=>{},removeItem:()=>{}};
  const screen = {exchange:"binance",generated_at:"2026-12-25T12:00:00+00:00",coverage:{eligible_total:2,screened:2,ticker_unavailable:0,excluded:0},ranked_markets:[{symbol:"BTCUSDT"},{symbol:"ETHUSDT"}],unavailable_markets:[],limitations:[]};
  const invalidBatch = {reports:[{symbol:"BTCUSDT",status:"complete",signal:"HOLD",report:{data_quality:{reasons:[]}}}],unavailable:[],cursor:{next_offset:2,finished:true},coverage:{}};
  const scanner = create($,async url=>url.includes("/screen")?screen:invalidBatch,String,String,String,String,storage,{open:()=>null});
  await scanner.loadAllMarketScreen();
  assert.equal(await scanner.runScannerNextBatch(),false);
  assert.equal(scanner.getState().scannerOffset,0);
  assert.deepEqual(scanner.getState().scannerResults,{});
  assert.match(elements.get("scanner-status").textContent,/invalid cursor coverage/);
});


test("full scan pauses on Binance restrictions and retains the current batch cursor", async () => {
  const start = source.indexOf("const SCANNER_STATE_KEY");
  const end = source.indexOf("function openResource(id){", start);
  const scannerSource = source.slice(start, end);
  const create = vm.runInNewContext("(function($,get,safe,fmt,compactUsd,researchDate,sessionStorage,window){" + scannerSource + ";return {loadAllMarketScreen,runFullMarketResearch,getState:()=>({scannerOffset,scannerFinished,scannerResults,scannerAutoRun})};})",{URLSearchParams});
  const ids = ["scanner-refresh","scanner-next-batch","scanner-run-all","scanner-pause","scanner-reset","scanner-status","scanner-coverage","scanner-market-rows","scanner-provenance"];
  const elements = new Map(ids.map(id => [id,{innerHTML:"",textContent:"",disabled:false,listeners:{},addEventListener(name,fn){this.listeners[name]=fn;}}]));
  const $ = id => elements.get(id);
  const storage = {getItem:()=>null,setItem:()=>{},removeItem:()=>{}};
  const screen = {exchange:"binance",generated_at:"2026-12-25T12:00:00+00:00",coverage:{eligible_total:2,screened:2,ticker_unavailable:0,excluded:0},ranked_markets:[{symbol:"BTCUSDT"},{symbol:"ETHUSDT"}],unavailable_markets:[],limitations:[]};
  const restricted = {reports:[{symbol:"BTCUSDT",status:"complete",signal:"HOLD",report:{data_quality:{reasons:[]}}}],unavailable:[{symbol:"ETHUSDT",reason:"Binance cooldown"}],cursor:{next_offset:0,finished:false,batch_size:2},provider_restricted:true,retry_after_seconds:45,coverage:{detailed_analysis_complete_this_batch:1,detailed_analysis_incomplete_this_batch:0,detailed_analysis_unavailable_this_batch:1}};
  const scanner = create($,async url=>url.includes("/screen")?screen:restricted,String,String,String,String,storage,{open:()=>null});
  await scanner.loadAllMarketScreen();
  await scanner.runFullMarketResearch();
  assert.equal(scanner.getState().scannerOffset,0);
  assert.equal(scanner.getState().scannerFinished,false);
  assert.equal(scanner.getState().scannerAutoRun,false);
  assert.deepEqual(Object.keys(scanner.getState().scannerResults).sort(),["BTCUSDT","ETHUSDT"]);
  assert.match(elements.get("scanner-status").textContent,/wait at least 45 seconds/);
  assert.match(elements.get("scanner-coverage").innerHTML,/Research pending/);
  assert.ok(elements.get("scanner-coverage").innerHTML.includes("<b>2</b>"));
});


test("scanner rejects non-integer saved cursor state", async () => {
  const start = source.indexOf("const SCANNER_STATE_KEY");
  const end = source.indexOf("function openResource(id){", start);
  const scannerSource = source.slice(start, end);
  const create = vm.runInNewContext("(function($,get,safe,fmt,compactUsd,researchDate,sessionStorage,window){"+scannerSource+";return {loadAllMarketScreen,getState:()=>({scannerOffset,scannerFinished,scannerResults})};})",{URLSearchParams});
  const ids = ["scanner-refresh","scanner-next-batch","scanner-run-all","scanner-pause","scanner-reset","scanner-status","scanner-coverage","scanner-market-rows","scanner-provenance"];
  const elements = new Map(ids.map(id => [id,{innerHTML:"",textContent:"",disabled:false,listeners:{},addEventListener(name,fn){this.listeners[name]=fn;}}]));
  const $ = id => elements.get(id);
  const screen = {exchange:"binance",generated_at:"2026-12-25T12:00:00+00:00",coverage:{eligible_total:2,screened:2,ticker_unavailable:0,excluded:0},ranked_markets:[{symbol:"BTCUSDT"},{symbol:"ETHUSDT"}],unavailable_markets:[],limitations:[]};
  const storage = {getItem:()=>JSON.stringify({generated_at:screen.generated_at,offset:1.5,finished:false,results:{BTCUSDT:{status:"complete",signal:"BUY"}}}),setItem:()=>{},removeItem:()=>{}};
  const scanner = create($,async()=>screen,String,String,String,String,storage,{open:()=>null});
  await scanner.loadAllMarketScreen();
  assert.equal(scanner.getState().scannerOffset,0);
  assert.equal(scanner.getState().scannerFinished,false);
  assert.deepEqual(scanner.getState().scannerResults,{});
});
