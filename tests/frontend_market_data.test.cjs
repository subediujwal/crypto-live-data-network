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
  assert.match(source, /async function get\(path,\{timeoutMs=15000,retryAuth=true\}=\{\}\)/);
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
  assert.match(source, /const retryAfter=Number\(response\.headers\.get\("Retry-After"\)\|\|detail\?\.retry_after_seconds\|\|detail\?\.retry_after\|\|body\.retry_after_seconds\|\|0\)/);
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



test("coin drawer signal pairs require exact mapped CoinLore ID, provider slug, name and symbol", async () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  const start = drawer.indexOf("const verifiedSignalAssets");
  const end = drawer.indexOf("\nasync function load(id,n)", start);
  assert.notEqual(start, -1);
  assert.notEqual(end, -1);
  const resolver = vm.runInNewContext(drawer.slice(start, end) + "\nresolveVerifiedSignalPair", {});
  assert.equal(await resolver("48543", { id: "48543", symbol: "SOL", name: "Solana" }), "SOLUSDT");
  assert.equal(await resolver("48543", { id: "48543", symbol: "SOL", name: "Solana" }, "sol-solana"), "SOLUSDT");
  assert.equal(await resolver("48543", { id: "48543", symbol: "SOL", name: "Solana" }, "sol-not-solana"), null);
  assert.equal(await resolver("999999", { id: "999999", symbol: "SOL", name: "Solana" }), null);
  assert.equal(await resolver("48543", { id: "999999", symbol: "SOL", name: "Solana" }), null);
  assert.equal(await resolver("48543", { id: "48543", symbol: "SOL", name: "Other Token" }), null);
});

test("coin drawer signal identity does not depend on capped ticker search", async () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  const start = drawer.indexOf("const verifiedSignalAssets");
  const end = drawer.indexOf("\nasync function load(id,n)", start);
  const requests = [];
  const resolver = vm.runInNewContext(drawer.slice(start, end) + "\nresolveVerifiedSignalPair", {
    get: async url => { requests.push(url); return { coins: [] }; }
  });
  assert.equal(await resolver("80", { id: "80", symbol: "ETH", name: "Ethereum" }), "ETHUSDT");
  assert.deepEqual(requests, []);
});

test("coin drawer distinguishes signal request failure from a genuine HOLD report", () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  assert.match(drawer, /state\.signal=\{unavailable:true,reason:"provider_request_failed",error:e\?\.message\|\|"Signal research request failed\."\}/);
  assert.ok(drawer.includes("<b>Signal unavailable</b>"));
  assert.match(drawer, /"UNAVAILABLE"/);
  assert.match(drawer, /typeof s\.reason==="string"/);
  assert.match(drawer, /No HOLD, BUY or SELL conclusion is inferred from a failed request/);
  assert.doesNotMatch(drawer, /state\.signal=\{signal:"HOLD",signal_eligible:false,research_status:"unavailable"/);
});

test("coin drawer leaves links and modified clicks to native browser navigation", () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  assert.match(drawer, /if\(e\.button!==0\|\|e\.metaKey\|\|e\.ctrlKey\|\|e\.shiftKey\|\|e\.altKey\)return/);
  assert.ok(drawer.includes("if(e.target.closest(\"a[href],button,input,select,textarea,[contenteditable='true']\"))return;"));
  assert.ok(drawer.includes("if(e.target.closest?.(\"a[href],button,input,select,textarea,[contenteditable='true']\"))return;"));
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
  assert.match(source, /\.sort\(\(a,b\)=>changeOf\(b\)-changeOf\(a\)\)/);
  assert.match(source, /\.sort\(\(a,b\)=>changeOf\(a\)-changeOf\(b\)\)/);
  assert.match(source, /const leadersList=unique\.slice\(\)\.sort/);
  assert.match(source, /leaders\.innerHTML=leadersList\.map\(assetMarkup\)/);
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


test("homepage CoinPaprika rows resolve by exact name and symbol against a consistent full catalogue", () => {
  assert.match(source, /async function resolveCoinLoreDirectoryIdentity\(symbol,name\)/);
  assert.match(source, /const catalogueStamp=first\.catalogue_received_at\|\|null/);
  assert.match(source, /data\.catalogue_received_at\|\|null\)!==catalogueStamp/);
  assert.match(source, /String\(c\.symbol\|\|""\)\.trim\(\)\.toUpperCase\(\)===symbol/);
  assert.match(source, /String\(c\.name\|\|""\)\.trim\(\)\.toLowerCase\(\)===name\.toLowerCase\(\)/);
  assert.match(source, /tab\.location\.replace\("\/asset\/"\+encodeURIComponent\(exact\.id\)/);
  assert.match(source, /No exact CoinLore name-and-symbol match was found/);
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


test("coin drawer signal pairs require exact mapped CoinLore ID, provider slug, name and symbol", async () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  const start = drawer.indexOf("const verifiedSignalAssets");
  const end = drawer.indexOf("\nasync function load(id,n)", start);
  assert.notEqual(start, -1);
  assert.notEqual(end, -1);
  const resolver = vm.runInNewContext(drawer.slice(start, end) + "\nresolveVerifiedSignalPair", {});
  assert.equal(await resolver("48543", { id: "48543", symbol: "SOL", name: "Solana" }), "SOLUSDT");
  assert.equal(await resolver("48543", { id: "48543", symbol: "SOL", name: "Solana" }, "sol-solana"), "SOLUSDT");
  assert.equal(await resolver("48543", { id: "48543", symbol: "SOL", name: "Solana" }, "sol-not-solana"), null);
  assert.equal(await resolver("999999", { id: "999999", symbol: "SOL", name: "Solana" }), null);
  assert.equal(await resolver("48543", { id: "999999", symbol: "SOL", name: "Solana" }), null);
  assert.equal(await resolver("48543", { id: "48543", symbol: "SOL", name: "Unrelated Token" }), null);
});

test("coin drawer signal identity does not depend on capped ticker search", async () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  const start = drawer.indexOf("const verifiedSignalAssets");
  const end = drawer.indexOf("\nasync function load(id,n)", start);
  const requests = [];
  const resolver = vm.runInNewContext(drawer.slice(start, end) + "\nresolveVerifiedSignalPair", {
    get: async url => { requests.push(url); return { coins: [] }; }
  });
  assert.equal(await resolver("80", { id: "80", symbol: "ETH", name: "Ethereum" }), "ETHUSDT");
  assert.deepEqual(requests, []);
});

test("coin drawer comparison loader fetches selected timeframe and validates exact API identity", async () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  const start = drawer.indexOf("async function loadComparison(");
  const end = drawer.indexOf("\nfunction comparisonLine(", start);
  assert.notEqual(start, -1);
  assert.notEqual(end, -1);
  const state = { comparisonRequest: 0, comparisonInterval: "7d", request: 12, comparison: null, comparisonError: null };
  const requests = [];
  const payload = { identity_mapping_verified: true, coin: { id: "80", pair: "ETHUSDT" }, bitcoin: { pair: "BTCUSDT" }, status: "available", observations: [] };
  const loader = vm.runInNewContext(drawer.slice(start, end) + "\nloadComparison", {
    state,
    verifiedSignalAssets: { "80": { pair: "ETHUSDT" } },
    get: async url => { requests.push(url); return payload; },
    render: () => {}
  });
  await loader("80", 12);
  assert.deepEqual(requests, ["/api/v1/coin-comparison/80/bitcoin?interval=7d"]);
  assert.equal(state.comparison, payload);
  assert.equal(state.comparisonError, null);
});

test("coin drawer comparison loader rejects a mismatched response pair", async () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  const start = drawer.indexOf("async function loadComparison(");
  const end = drawer.indexOf("\nfunction comparisonLine(", start);
  const state = { comparisonRequest: 0, comparisonInterval: "1h", request: 3, comparison: null, comparisonError: null };
  const loader = vm.runInNewContext(drawer.slice(start, end) + "\nloadComparison", {
    state,
    verifiedSignalAssets: { "80": { pair: "ETHUSDT" } },
    get: async () => ({ identity_mapping_verified: true, coin: { id: "80", pair: "BNBUSDT" }, bitcoin: { pair: "BTCUSDT" } }),
    render: () => {}
  });
  await loader("80", 3);
  assert.equal(state.comparison, null);
  assert.match(state.comparisonError.message, /did not confirm the exact supported asset/);
});

test("coin drawer timeframe controls invoke the comparison loader", () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  assert.match(drawer, /data-cd-timeframe/);
  assert.match(drawer, /state\.comparisonInterval=interval/);
  assert.match(drawer, /loadComparison\(state\.id,state\.request\)/);
  assert.match(drawer, /function comparisonLine\(values,label\)/);
  assert.doesNotMatch(drawer, /HOLD \/ INSUFFICIENT DATA/);
});

test("coin drawer requires backend signal_eligible true before showing conditional BUY or SELL", () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  assert.match(drawer, /s\.signal_eligible===true&&\(sig==="BUY"\|\|sig==="SELL"\)/);
});


test("Top 100, homepage leaders and global directory rows are intercepted by the drawer before legacy navigation", () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  assert.match(drawer, /document\.addEventListener\("click",onClick,true\)/);
  assert.match(drawer, /e\.target\.closest\("\[data-coin-id\],\[data-home-asset\],\[data-asset-id\]"\)/);
  assert.match(drawer, /e\.stopImmediatePropagation\(\);openFromRow\(row\)/);
  assert.match(drawer, /const id=await resolveCoinLoreId\(details\)/);
  assert.match(source, /data-coin-id=/);
  assert.match(source, /data-home-asset=/);
});

test("CoinPaprika provider slug resolves through the complete CoinLore identity catalogue", async () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  const start = drawer.indexOf("async function resolveCoinLoreId(");
  const end = drawer.indexOf("\nasync function openFromRow", start);
  const requests = [];
  const resolver = vm.runInNewContext("(" + drawer.slice(start, end) + ")", {
    URLSearchParams,
    verifiedSignalAssets: { "48543": { coinpaprikaId: "sol-solana", name: "Solana", symbol: "SOL", pair: "SOLUSDT" } },
    get: async url => {
      requests.push(url);
      return { id: "48543", symbol: "SOL", name: "Solana", match_count: 1, identity_match: "exact_name_symbol_in_complete_catalogue" };
    },
  });
  assert.equal(await resolver({ id: "sol-solana", symbol: "SOL", name: "Solana" }), "48543");
  assert.deepEqual(requests, ["/api/v1/coins/resolve?symbol=SOL&name=Solana"]);
});

test("supported CoinPaprika slug cannot be paired with a different name or symbol", async () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  const start = drawer.indexOf("async function resolveCoinLoreId(");
  const end = drawer.indexOf("\nasync function openFromRow", start);
  let requests = 0;
  const resolver = vm.runInNewContext("(" + drawer.slice(start, end) + ")", {
    URLSearchParams,
    verifiedSignalAssets: { "48543": { coinpaprikaId: "sol-solana", name: "Solana", symbol: "SOL", pair: "SOLUSDT" } },
    get: async () => { requests++; return { id: "48543", symbol: "SOL", name: "Solana", match_count: 1, identity_match: "exact_name_symbol_in_complete_catalogue" }; },
  });
  await assert.rejects(
    resolver({ id: "sol-solana", symbol: "OTHER", name: "Other Asset" }),
    /provider slug does not match the mapped asset/
  );
  assert.equal(requests, 0);
});

test("CoinLore identity resolver refuses incomplete or mismatched catalogue results", async () => {
  const drawer = fs.readFileSync(path.join(webDir, "coin-detail.js"), "utf8");
  const start = drawer.indexOf("async function resolveCoinLoreId(");
  const end = drawer.indexOf("\nasync function openFromRow", start);
  const resolver = vm.runInNewContext("(" + drawer.slice(start, end) + ")", {
    URLSearchParams,
    verifiedSignalAssets: { "48543": { coinpaprikaId: "sol-solana", name: "Solana", symbol: "SOL", pair: "SOLUSDT" } },
    get: async () => ({ id: "48543", symbol: "SOL", name: "Different Asset", match_count: 1, identity_match: "exact_name_symbol_in_complete_catalogue" }),
  });
  await assert.rejects(
    resolver({ id: "sol-solana", symbol: "SOL", name: "Solana" }),
    /complete CoinLore catalogue did not confirm one exact name-and-symbol identity/
  );
});


test("USD-M Futures dashboard has one manually initiated top-50/top-100 scanner using the async job API", () => {
  assert.equal((html.match(/id="futures-market-scanner"/g) || []).length, 1);
  assert.match(html, /id="futures-scan-start"/);
  assert.match(html, /id="futures-scan-pairs"/);
  assert.doesNotMatch(html, /futures-scan-jobs\.js|id="futures-scan-jobs"|id="futures-job-start"/);
  assert.match(source, /async function startFuturesScan\(\)/);
  assert.match(source, /async function pollFuturesScanJob\(scanId,startedAt\)/);
  assert.match(source, /\/api\/v1\/scanner\/futures\/scan\?/);
  assert.match(source, /\/api\/v1\/scanner\/scans\//);
  assert.match(source, /credentials:"same-origin"/);
  assert.match(source, /Date\.now\(\)-startedAt>20\*60\*1000/);
  assert.match(source, /signal_status==="candidate"/);
  assert.match(source, /signal_status==="wait"/);
  assert.match(source, /const waitsList=rows\.filter\(row=>row\.signal_status==="wait"\)/);
  assert.match(source, /const unavailableList=rows\.filter\(row=>row\.signal_status==="unavailable"\)/);
  assert.match(source, /futures-scan-unavailable-list/);
  assert.match(source, /unavailable/);
  assert.match(source, /No candidate is fabricated/);
  assert.doesNotMatch(source, /setInterval\s*\(/, "polling must be bounded and tied to a manually started scan");
});

test("Futures scanner candidates and WAIT rows open the selected contract chart in a new tab", () => {
  assert.match(source, /futures-scan-open-chart/);
  assert.match(source, /target="_blank" rel="noopener noreferrer"/);
  assert.match(source, /encodeURIComponent\(row\.symbol\)/);
  assert.match(html, /id="futures-detail-open"/);
  assert.match(source, /function renderFuturesCandles\(report\)/);
  assert.match(source, /section\.status!=="available"/);
  assert.ok(cssForTest.includes(".futures-chart-workspace"));
  assert.ok(cssForTest.includes(".futures-scan-controls"));
  assert.ok(cssForTest.includes('body[data-view="futures-market-scanner"] #futures-market-scanner'));
  assert.ok(cssForTest.includes('body[data-view="futures-research"] #futures-research'));
  assert.ok(cssForTest.includes('body[data-view="market-scanner"] #market-scanner'));
});

test("Futures scan summary keeps BUY, SELL, WAIT, unavailable, candle coverage and request weight distinct", () => {
  for (const label of ["BUY","SELL","WAIT","UNAVAILABLE","CANDLE COVERAGE","REQUEST WEIGHT"]) {
    assert.ok(source.includes(">"+label+"<") || source.includes(label), "missing "+label);
  }
  assert.match(source, /signals_buy/);
  assert.match(source, /signals_sell/);
  assert.match(source, /signals_wait/);
  assert.match(source, /coverage\.unavailable/);
});


test("continuous scanner waits for the full provider cooldown plus the 60-second safety buffer", () => {
  const loopStart = source.indexOf("let scannerCooldownTimer=null;");
  const loopEnd = source.indexOf("\nfunction setScannerStartVisible", loopStart);
  assert.notEqual(loopStart, -1, "scanner cooldown and automatic-loop controller must exist");
  assert.notEqual(loopEnd, -1, "automatic-loop controller must be complete");
  const controllerSource = source.slice(loopStart, loopEnd);
  assert.match(controllerSource, /const SCANNER_AUTO_LOOP_BUFFER_SECONDS=60/);

  function createHarness(cooldownSeconds) {
    let now = 100000;
    let nextTimerId = 0;
    const timers = new Map();
    const starts = [];
    const messages = [];
    const statuses = [];
    class FakeDate extends Date {
      static now() { return now; }
    }
    const context = {
      Date: FakeDate,
      setTimeout(callback, delay) {
        const id = ++nextTimerId;
        timers.set(id, { callback, delay });
        return id;
      },
      clearTimeout(id) { timers.delete(id); },
      scannerActiveJobId: null,
      scannerCooldownDurable: true,
      $: () => ({ hidden: false }),
      scannerSetStatus: value => statuses.push(value),
      scannerMessage: value => messages.push(value),
      setScannerStartVisible: () => {},
      startWholeMarketScan: options => starts.push(options),
    };
    vm.runInNewContext(controllerSource, context);
    vm.runInNewContext(
      "scannerCooldownDurable=true; setScannerAutoLoopEnabled(true); scheduleNextScannerCycle(" + cooldownSeconds + ", 418);",
      context
    );
    const deadline = now + (cooldownSeconds + 60) * 1000;
    return {
      timers, starts, messages, statuses, deadline,
      advanceTo(value) { now = value; },
      runNextTimer() {
        const entry = timers.entries().next().value;
        assert.ok(entry, "expected a scheduled one-shot timer");
        timers.delete(entry[0]);
        entry[1].callback();
      },
      stop() {
        vm.runInNewContext(
          'stopScannerAutoLoop("Stopped by test");',
          context
        );
      },
    };
  }

  for (const cooldownSeconds of [0, 120, 900]) {
    const h = createHarness(cooldownSeconds);
    h.advanceTo(h.deadline - 1);
    h.runNextTimer();
    assert.equal(h.starts.length, 0, "must not restart before cooldown plus buffer");
    h.advanceTo(h.deadline);
    h.runNextTimer();
    assert.equal(h.starts.length, 1);
    assert.equal(h.starts[0].automatic, true);
  }
});

test("stopping continuous scanner clears its pending automatic restart", () => {
  const loopStart = source.indexOf("let scannerCooldownTimer=null;");
  const loopEnd = source.indexOf("\nfunction setScannerStartVisible", loopStart);
  const controllerSource = source.slice(loopStart, loopEnd);
  const timers = new Map();
  let timerId = 0;
  let starts = 0;
  const context = {
    Date,
    setTimeout(callback, delay) { timers.set(++timerId, { callback, delay }); return timerId; },
    clearTimeout(id) { timers.delete(id); },
    scannerActiveJobId: null,
    scannerCooldownDurable: true,
    $: () => ({ hidden: false }),
    scannerSetStatus: () => {},
    scannerMessage: () => {},
    setScannerStartVisible: () => {},
    startWholeMarketScan: () => { starts++; },
  };
  vm.runInNewContext(controllerSource, context);
  vm.runInNewContext("scannerCooldownDurable=true; setScannerAutoLoopEnabled(true); scheduleNextScannerCycle(300, 418);", context);
  assert.ok(timers.size > 0);
  vm.runInNewContext('stopScannerAutoLoop("Stopped by test");', context);
  assert.equal(timers.size, 0);
  assert.equal(starts, 0);
});



test("continuous scanner refuses automatic restart without confirmed durable cooldown storage", () => {
  const loopStart = source.indexOf("let scannerCooldownTimer=null;");
  const loopEnd = source.indexOf("\nfunction setScannerStartVisible", loopStart);
  const controllerSource = source.slice(loopStart, loopEnd);
  const timers = new Map();
  const context = {
    Date,
    setTimeout(callback, delay) { timers.set(timers.size + 1, { callback, delay }); return timers.size; },
    clearTimeout(id) { timers.delete(id); },
    scannerActiveJobId: null,
    scannerCooldownDurable: false,
    $: () => ({ hidden: false }),
    scannerSetStatus: () => {},
    scannerMessage: () => {},
    setScannerStartVisible: () => {},
    startWholeMarketScan: () => assert.fail("automatic scan must not start"),
  };
  vm.runInNewContext(controllerSource, context);
  vm.runInNewContext("setScannerAutoLoopEnabled(true); scheduleNextScannerCycle(120, 418);", context);
  assert.equal(timers.size, 0);
  assert.equal(vm.runInNewContext("scannerAutoLoopEnabled", context), false);
});

test("scanner owner sessions reauthenticate protected reads and writes after expiry", () => {
  assert.ok(source.includes("async function ensureScannerOwnerLogin()"));
  assert.ok(source.includes("/api/v1/scanner/auth/session"));
  assert.ok(source.includes("/api/v1/scanner/auth/login"));
  assert.ok(source.includes("/api/v1/scanner/auth/logout"));
  assert.ok(source.includes('async function get(path,{timeoutMs=15000,retryAuth=true}={})'));
  assert.ok(source.includes('async function post(path,{timeoutMs=15000,headers={},retryAuth=true}={})'));
  assert.ok(source.includes('if(retryAuth&&response.status===401&&detail?.error==="scanner_owner_auth_required")'));
});



function scannerOwnerRequestHarness(fetchImpl, promptValue) {
  const authStart = source.indexOf("let scannerOwnerLoginPromise=null;");
  const authEnd = source.indexOf("\nasync function scannerRequest", authStart);
  const getStart = source.indexOf("async function get(path,{timeoutMs=15000,retryAuth=true}={})");
  const requestEnd = source.indexOf("\nasync function loadHealth()", getStart);
  assert.notEqual(authStart, -1, "scanner owner auth state must exist");
  assert.notEqual(authEnd, -1, "scanner owner auth helper must be complete");
  assert.notEqual(getStart, -1, "shared GET helper must exist");
  assert.notEqual(requestEnd, -1, "shared GET/POST helpers must be complete");
  const context = {
    API: "",
    fetch: fetchImpl,
    window: { prompt: () => promptValue },
    $: () => ({ hidden: true }),
    AbortController,
    setTimeout,
    clearTimeout,
    Number,
    Error,
    Promise,
  };
  const helpers = source.slice(authStart, authEnd) + "\n" + source.slice(getStart, requestEnd);
  return vm.runInNewContext(helpers + "\n({ get, post })", context);
}

test("expired owner sessions reauthenticate and retry protected GET and POST exactly once", async () => {
  for (const method of ["GET", "POST"]) {
    const calls = [];
    let protectedAttempts = 0;
    const helpers = scannerOwnerRequestHarness(async (url, options = {}) => {
      calls.push({ url, options });
      if (url.endsWith("/api/v1/scanner/auth/session")) {
        return { ok: true, status: 200, json: async () => ({ authenticated: false }) };
      }
      if (url.endsWith("/api/v1/scanner/auth/login")) {
        return { ok: true, status: 200, json: async () => ({ authenticated: true }) };
      }
      protectedAttempts += 1;
      if (protectedAttempts === 1) {
        return {
          ok: false,
          status: 401,
          json: async () => ({ detail: { error: "scanner_owner_auth_required" } }),
          headers: { get: () => null },
        };
      }
      return { ok: true, status: 200, json: async () => ({ ok: true }) };
    }, "test-owner-password");

    const result = method === "GET"
      ? await helpers.get("/protected-resource")
      : await helpers.post("/protected-resource");

    assert.deepEqual(JSON.parse(JSON.stringify(result)), { ok: true });
    assert.equal(protectedAttempts, 2, method + " should retry once after successful login");
    assert.equal(calls.filter(call => call.url.endsWith("/api/v1/scanner/auth/login")).length, 1);
    assert.equal(calls[0].options.credentials, "same-origin");
    assert.equal(calls.at(-1).options.credentials, "same-origin");
    assert.equal(calls.filter(call => call.url.endsWith("/api/v1/scanner/auth/session")).length, 1);
  }
});

function scannerOwnerAuthHarness(fetchImpl, promptValue) {
  const start = source.indexOf("let scannerOwnerLoginPromise=null;");
  const end = source.indexOf("\nasync function scannerRequest", start);
  assert.notEqual(start, -1, "scanner owner auth state must exist");
  assert.notEqual(end, -1, "scanner owner auth helper must be complete");
  const authSource = source.slice(start, end);
  const logout = { hidden: true };
  let promptCount = 0;
  const context = {
    API: "",
    fetch: fetchImpl,
    window: { prompt: () => { promptCount += 1; return promptValue; } },
    $: id => id === "scanner-owner-logout" ? logout : null,
  };
  const ensureLogin = vm.runInNewContext(authSource + "\nensureScannerOwnerLogin;", context);
  return { ensureLogin, logout, get promptCount() { return promptCount; } };
}

test("scanner owner auth reuses an existing same-origin HttpOnly session without prompting", async () => {
  const calls = [];
  const h = scannerOwnerAuthHarness(async (url, options) => {
    calls.push({ url, options });
    return { ok: true, status: 200, json: async () => ({ authenticated: true }) };
  }, null);
  assert.equal(await h.ensureLogin(), true);
  assert.equal(calls.length, 1);
  assert.match(calls[0].url, /\/api\/v1\/scanner\/auth\/session$/);
  assert.equal(calls[0].options.credentials, "same-origin");
  assert.equal(h.logout.hidden, false);
  assert.equal(h.promptCount, 0);
});

test("scanner owner auth posts the prompted password only to the same-origin login endpoint", async () => {
  const calls = [];
  const h = scannerOwnerAuthHarness(async (url, options) => {
    calls.push({ url, options });
    if (url.endsWith("/session")) {
      return { ok: true, status: 200, json: async () => ({ authenticated: false }) };
    }
    return { ok: true, status: 200, json: async () => ({ authenticated: true }) };
  }, "test-owner-password");
  assert.equal(await h.ensureLogin(), true);
  assert.equal(h.promptCount, 1);
  assert.equal(calls.length, 2);
  assert.match(calls[1].url, /\/api\/v1\/scanner\/auth\/login$/);
  assert.equal(calls[1].options.method, "POST");
  assert.equal(calls[1].options.credentials, "same-origin");
  assert.equal(calls[1].options.headers["X-Requested-With"], "XMLHttpRequest");
  assert.deepEqual(JSON.parse(calls[1].options.body), { password: "test-owner-password" });
  assert.equal(h.logout.hidden, false);
  assert.doesNotMatch(source, /localStorage|sessionStorage/);
});

test("scanner owner auth cancellation never sends a login request", async () => {
  const calls = [];
  const h = scannerOwnerAuthHarness(async (url, options) => {
    calls.push({ url, options });
    return { ok: true, status: 200, json: async () => ({ authenticated: false }) };
  }, null);
  assert.equal(await h.ensureLogin(), false);
  assert.equal(h.promptCount, 1);
  assert.equal(calls.length, 1);
  assert.match(calls[0].url, /\/api\/v1\/scanner\/auth\/session$/);
  assert.equal(h.logout.hidden, true);
});



function scannerOwnerDialogHarness(){
  const listeners=new Map();
  const element=()=>({
    value:"",type:"",textContent:"",innerHTML:"",hidden:false,attributes:{},
    addEventListener(name,fn){listeners.set(this.id+":"+name,fn);},
    removeEventListener(name){listeners.delete(this.id+":"+name);},
    setAttribute(name,value){this.attributes[name]=value;},
    focus(){this.focused=true;},
  });
  const form=element();form.id="form";
  const input=element();input.id="scanner-owner-password";
  const toggle=element();toggle.id="scanner-owner-password-toggle";
  const cancel=element();cancel.id="scanner-owner-login-cancel";
  const dialog=element();dialog.id="scanner-owner-login-dialog";
  dialog.open=false;
  dialog.querySelector=selector=>({"form":form,"#scanner-owner-password":input,"#scanner-owner-password-toggle":toggle,"#scanner-owner-login-cancel":cancel})[selector];
  dialog.showModal=()=>{dialog.open=true;};
  dialog.close=()=>{dialog.open=false;};
  const document={
    getElementById:id=>id===dialog.id?dialog:null,
    createElement:tag=>{assert.equal(tag,"dialog");return dialog;},
    body:{appendChild(){}},
  };
  const context={document,window:{prompt:()=>{throw new Error("browser prompt must not be used when a document exists");}},Promise,setTimeout:fn=>fn()};
  const start=source.indexOf("function requestScannerOwnerPassword(){");
  const end=source.indexOf("\nasync function ensureScannerOwnerLogin()",start);
  assert.notEqual(start,-1);assert.notEqual(end,-1);
  const request=vm.runInNewContext(source.slice(start,end)+"\nrequestScannerOwnerPassword;",context);
  return {request,dialog,input,toggle,cancel,form,listeners};
}

test("owner login uses an in-page dialog with show/hide and submits the password", async()=>{
  const h=scannerOwnerDialogHarness();
  const pending=h.request();
  assert.equal(h.dialog.open,true);
  assert.match(source,/id="scanner-owner-login-title"/);
  assert.match(source,/dialog\.setAttribute\("aria-labelledby","scanner-owner-login-title"\)/);
  assert.equal(h.input.type,"password");
  assert.match(source,/autocomplete="current-password"/);
  h.listeners.get("scanner-owner-password-toggle:click")();
  assert.equal(h.input.type,"text");
  assert.equal(h.toggle.textContent,"Hide");
  h.listeners.get("scanner-owner-password-toggle:click")();
  assert.equal(h.input.type,"password");
  h.input.value="owner-test-secret";
  let prevented=false;
  h.listeners.get("form:submit")({preventDefault(){prevented=true;}});
  assert.equal(prevented,true);
  assert.equal(await pending,"owner-test-secret");
  assert.equal(h.dialog.open,false);
  assert.equal(h.input.value,"");
});

test("owner login dialog cancellation resolves without a password", async()=>{
  const h=scannerOwnerDialogHarness();
  const pending=h.request();
  h.listeners.get("scanner-owner-login-cancel:click")();
  assert.equal(await pending,null);
  assert.equal(h.dialog.open,false);
});

test("owner login dialog closes cleanly when the native dialog cancel event fires", async()=>{
  const h=scannerOwnerDialogHarness();
  const pending=h.request();
  h.listeners.get("scanner-owner-login-dialog:cancel")();
  assert.equal(await pending,null);
  assert.equal(h.dialog.open,false);
});

test("owner login dialog rejects an empty submission without closing", async()=>{
  const h=scannerOwnerDialogHarness();
  const pending=h.request();
  let prevented=false;
  h.listeners.get("form:submit")({preventDefault(){prevented=true;}});
  assert.equal(prevented,true);
  assert.equal(h.input.focused,true);
  assert.equal(h.dialog.open,true);
  h.listeners.get("scanner-owner-login-cancel:click")();
  assert.equal(await pending,null);
});

test("scanner page distinguishes missing results from owner and provider access failures", () => {
  const start = source.indexOf("function scannerLoadErrorPresentation(error){");
  const end = source.indexOf("\nasync function loadLatestScannerJob", start);
  assert.notEqual(start, -1, "scanner error presentation helper must exist");
  assert.notEqual(end, -1, "scanner error presentation helper must be complete");
  const helper = source.slice(start, end);
  const present = vm.runInNewContext(helper + "\nscannerLoadErrorPresentation;", {
    Number,
  });
  const missing = present({ status: 404, message: "Not found." });
  assert.equal(missing.status, "SCANNER RESULT NOT AVAILABLE");
  assert.match(missing.message, /does not by itself mean private mode is required/);
  const owner = present({ status: 401, message: "Owner session required." });
  assert.equal(owner.status, "OWNER SIGN-IN REQUIRED");
  const provider = present({ status: 451, message: "Provider data-use clearance is not enabled." });
  assert.equal(provider.status, "PROVIDER PERMISSION BLOCKED");
  const disabled = present({ status: 503, message: "Scanner provider access is disabled." });
  assert.equal(disabled.status, "SCANNER NOT CONFIGURED");
});


test("scanner start handler uses accurate error presentation and stops on provider policy blocks", () => {
  const start = source.indexOf("async function startWholeMarketScan(options={})");
  const end = source.indexOf("}finally{", start);
  assert.notEqual(start, -1);
  assert.notEqual(end, -1);
  const handler = source.slice(start, end);
  assert.ok(handler.includes("scannerLoadErrorPresentation(error)"));
  assert.ok(!handler.includes("PRIVATE MODE REQUIRED"));
  assert.ok(handler.includes("[401,403,404,451,503].includes(error.status)"));
});
