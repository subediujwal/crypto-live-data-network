const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");

const webDir = path.join(__dirname, "..", "app", "web");
const source = fs.readFileSync(path.join(webDir, "app.js"), "utf8");
const html = fs.readFileSync(path.join(webDir, "index.html"), "utf8");
const start = source.indexOf("async function loadPrices(){");
const end = source.indexOf("\n}\n\nlet selectedCoinName", start);
assert.notEqual(start, -1, "dashboard price loader must exist");
assert.notEqual(end, -1, "dashboard price loader must be complete");
const loaderSource = source.slice(start, end + 2);
const metaStart = source.indexOf("function updateTradeMeta(key){");
const metaEnd = source.indexOf("\nasync function loadPrices", metaStart);
assert.notEqual(metaStart, -1, "trade freshness renderer must exist");
assert.notEqual(metaEnd, -1, "trade freshness renderer must be complete");
const metaSource = source.slice(metaStart, metaEnd);
const getStart = source.indexOf("async function get(path,");
const getEnd = source.indexOf("\nasync function loadHealth", getStart);
assert.notEqual(getStart, -1, "bounded API request helper must exist");
const getSource = source.slice(getStart, getEnd);

function harness(get) {
  const elements = new Map(["btc-price", "btc-meta", "eth-price", "eth-meta"].map(id => [id, { textContent: "" }]));
  const context = {
    pricesLoading: false,
    nextPriceRefreshAt: 0,
    displayedTrades: {},
    Date,
    Number,
    Promise,
    get,
    fmt: (value, quote) => value == null ? "—" : String(value) + " " + quote,
    $: id => elements.get(id) || { textContent: "" },
  };
  context.updateTradeMeta = vm.runInNewContext("(" + metaSource + ")", context);
  const loadPrices = vm.runInNewContext("(" + loaderSource + ")", context);
  return { loadPrices, elements, context };
}

const freshTrade = (price, product) => ({
  exchange: "coinbase",
  symbol: product,
  price,
  source_timestamp: new Date().toISOString(),
  received_at: new Date().toISOString(),
  data_status: "verified_recent_trade",
  live_verified: true,
  freshness: { age_ms: 1200, max_age_ms: 30000 },
});

test("dashboard price cards request Coinbase native USD products, not failing Binance routes", async () => {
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
  assert.match(h.elements.get("btc-meta").textContent, /event age \d+s/);
  assert.match(h.elements.get("btc-meta").textContent, /BTC-USD/);
  assert.match(h.elements.get("btc-meta").textContent, /event .*received/);
});


test("displayed Coinbase trade ages continuously and becomes stale after its event-time limit", async () => {
  const h = harness(async url => freshTrade("67000", url.includes("BTC-USD") ? "BTC-USD" : "ETH-USD"));
  await h.loadPrices();
  assert.match(h.elements.get("btc-meta").textContent, /LIVE-VERIFIED/);
  h.context.displayedTrades.btc.trade.source_timestamp = new Date(Date.now() - 45000).toISOString();
  h.context.updateTradeMeta("btc");
  assert.match(h.elements.get("btc-meta").textContent, /STALE/);
  assert.doesNotMatch(h.elements.get("btc-meta").textContent, /LIVE-VERIFIED/);
});

test("stale Coinbase trade is displayed as stale, never live-verified", async () => {
  const h = harness(async url => ({
    ...freshTrade("66000", url.includes("BTC-USD") ? "BTC-USD" : "ETH-USD"),
    live_verified: false,
    data_status: "stale_trade",
    source_timestamp: new Date(Date.now() - 90000).toISOString(),
    freshness: { age_ms: 90000, max_age_ms: 30000 },
  }));
  await h.loadPrices();
  assert.match(h.elements.get("btc-meta").textContent, /STALE/);
  assert.doesNotMatch(h.elements.get("btc-meta").textContent, /LIVE-VERIFIED/);
});

test("failed Coinbase trade clears the old price and exposes provider error", async () => {
  const h = harness(async () => { throw new Error("upstream timeout"); });
  h.elements.get("btc-price").textContent = "old price";
  await h.loadPrices();
  assert.equal(h.elements.get("btc-price").textContent, "—");
  assert.match(h.elements.get("btc-meta").textContent, /UNAVAILABLE/);
  assert.match(h.elements.get("btc-meta").textContent, /upstream timeout/);
});

test("overlapping dashboard price refreshes are skipped", async () => {
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  let calls = 0;
  const h = harness(async url => { calls++; await pending; return freshTrade("100", url.includes("BTC-USD") ? "BTC-USD" : "ETH-USD"); });
  const first = h.loadPrices();
  await h.loadPrices();
  assert.equal(calls, 2, "only the first refresh should start one request per asset");
  release();
  await first;
  assert.equal(h.context.pricesLoading, false);
});


test("API helper aborts timed-out requests with a visible timeout message", async () => {
  const context = { API: "", AbortController, setTimeout, clearTimeout, Promise, Error, Number, fetch: (_url, options) => new Promise((_resolve, reject) => {
    options.signal.addEventListener("abort", () => { const error = new Error("aborted"); error.name = "AbortError"; reject(error); }, { once: true });
  }) };
  const get = vm.runInNewContext("(" + getSource + ")", context);
  await assert.rejects(get("/slow", { timeoutMs: 10 }), /Request timed out after 1 seconds/);
});

test("API helper forwards caller cancellation to fetch", async () => {
  let requestSignal;
  const context = { API: "", AbortController, setTimeout, clearTimeout, Promise, Error, Number, fetch: (_url, options) => {
    requestSignal = options.signal;
    return new Promise((_resolve, reject) => requestSignal.addEventListener("abort", () => { const error = new Error("aborted"); error.name = "AbortError"; reject(error); }, { once: true }));
  } };
  const get = vm.runInNewContext("(" + getSource + ")", context);
  const caller = new AbortController();
  const pending = get("/chart", { signal: caller.signal, timeoutMs: 1000 });
  caller.abort();
  await assert.rejects(pending, error => error.name === "AbortError");
  assert.equal(requestSignal.aborted, true);
});

test("chart requests cancel superseded work and validate venue, product, timeframe and candle order", () => {
  assert.match(source, /let chartController=null;/);
  assert.match(source, /if\(chartController\)chartController\.abort\(\)/);
  assert.match(source, /get\(endpoint,\{signal:requestController\.signal\}\)/);
  assert.match(source, /d\.exchange!==exchange/);
  assert.match(source, /d\.symbol!==venueSymbol/);
  assert.match(source, /d\.timeframe!==expectedTimeframe/);
  assert.match(source, /v\.t<=values\[i-1\]\.t/);
  assert.match(source, /typeof c\.is_closed!=="boolean"/);
  assert.match(source, /document\.addEventListener\("visibilitychange"/);
});


test("full dashboard startup runs with the optional refresh control absent", async () => {
  const ids = [...html.matchAll(/id="([^"]+)"/g)].map(match => match[1]);
  const makeElement = id => ({
    id, value: id === "chart-symbol" ? "BTCUSDT" : id === "chart-interval" ? "1h" : id === "chart-exchange" ? "coinbase" : "",
    textContent: "", innerHTML: "", href: "", hidden: false, dataset: {}, style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    addEventListener() {}, querySelector() { return makeElement(id + "-child"); },
    querySelectorAll() { return []; }, getBoundingClientRect() { return { width: 640, height: 300 }; },
    getContext() { return null; }, closest() { return null; }, setPointerCapture() {},
    parentElement: { clientWidth: 640 },
  });
  const elements = new Map(ids.map(id => [id, makeElement(id)]));
  const requests = [];
  const context = {
    document: {
      getElementById: id => id === "refresh" ? null : elements.get(id) || null,
      querySelectorAll: () => [],
      addEventListener() {},
      hidden: false,
    },
    window: { location: { pathname: "/" }, devicePixelRatio: 1, addEventListener() {} },
    localStorage: { getItem: () => "[]", setItem() {} },
    fetch: async (url) => {
      requests.push(url);
      return { ok: false, status: 503, json: async () => ({ detail: { error: "mock provider unavailable" } }), headers: { get: () => null } };
    },
    AbortController, URLSearchParams, setTimeout: () => 1, clearTimeout() {}, setInterval: () => 1,
    console: { log() {}, warn() {}, error() {} },
  };
  assert.doesNotThrow(() => vm.runInNewContext(source, context));
  await new Promise(resolve => setImmediate(resolve));
  assert.ok(requests.some(url => url.includes("/api/v1/last-trade/coinbase/BTC-USD")));
  assert.ok(requests.some(url => url.includes("/api/v1/candles/coinbase/BTC-USD")));
});

test("dashboard starts without the optional refresh button and defaults chart to Coinbase", () => {
  assert.match(source, /const refreshButton=\$\("refresh"\);if\(refreshButton\)refreshButton\.addEventListener/);
  assert.match(source, /loadHealth\(\);loadPrices\(\);loadGlobalCoins\(\);loadExchangeSnapshots\(\);/);
  assert.match(html, /<option value="coinbase" selected>Coinbase<\/option>/);
  assert.match(html, /BITCOIN \/ USD · COINBASE/);
  assert.match(html, /ETHEREUM \/ USD · COINBASE/);
  const referencedIds = [...source.matchAll(/\$\("([^"]+)"\)/g)].map(match => match[1]);
  const missingIds = [...new Set(referencedIds)].filter(id => !html.includes('id="' + id + '"'));
  assert.deepEqual(missingIds, ["refresh"], "only the explicitly optional refresh control may be absent");
  assert.match(source, /const refreshButton=\$\("refresh"\);if\(refreshButton\)/);
});
