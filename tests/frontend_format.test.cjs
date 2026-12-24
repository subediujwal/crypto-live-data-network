const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");

const source = fs.readFileSync(
  path.join(__dirname, "..", "app", "web", "app.js"),
  "utf8",
);
const start = source.indexOf("function fmt(");
assert.notEqual(start, -1, "market price formatter must exist");
const end = source.indexOf("\n}", start);
assert.notEqual(end, -1, "market price formatter must be a complete function");
const fmt = vm.runInNewContext(`(${source.slice(start, end + 2)})`, { Intl });

test("missing market values render as unavailable, never as zero", () => {
  assert.equal(fmt(null), "—");
  assert.equal(fmt(undefined), "—");
  assert.equal(fmt(""), "—");
  assert.equal(fmt("not-a-price"), "—");
});

test("valid USD and USDT prices retain their currency formatting", () => {
  assert.equal(fmt(0), "$0.00");
  assert.equal(fmt(1.25), "$1.25");
  assert.equal(fmt("67234.12", "USDT"), "67,234.12 USDT");
});
