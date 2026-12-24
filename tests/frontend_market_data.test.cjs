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
  assert.match(h.elements.get("btc-meta").textContent, /event age 1s/);
  assert.match(h.elements.get("btc-meta").textContent, /BTC-USD/);
  assert.match(h.elements.get("btc-meta").textContent, /event .*received/);
});

test("stale Coinbase trade is displayed as stale, never live-verified", async () => {
  const h = harness(async url => ({
    ...freshTrade("66000", url.includes("BTC-USD") ? "BTC-USD" : "ETH-USD"),
    live_verified: false,
    data_status: "stale_trade",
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

test("dashboard starts without the optional refresh button and defaults chart to Coinbase", () => {
  assert.match(source, /const refreshButton=\$\("refresh"\);if\(refreshButton\)refreshButton\.addEventListener/);
  assert.match(source, /loadHealth\(\);loadPrices\(\);loadGlobalCoins\(\);loadExchangeSnapshots\(\);/);
  assert.match(html, /<option value="coinbase" selected>Coinbase<\/option>/);
  assert.match(html, /BITCOIN \/ USD · COINBASE/);
  assert.match(html, /ETHEREUM \/ USD · COINBASE/);
  const referencedIds = [...source.matchAll(/\\$\\("([^"]+)"\\)/g)].map(match => match[1]);
  const missingIds = [...new Set(referencedIds)].filter(id => !html.includes('id="' + id + '"'));
  assert.deepEqual(missingIds, ["refresh"], "only the explicitly optional refresh control may be absent");
  assert.match(source, /const refreshButton=\\$\\("refresh"\\);if\\(refreshButton\\)/);
});
