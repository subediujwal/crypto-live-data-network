# Scan coverage accounting contract

Status: **implemented in the scanner API and covered by deterministic monotonicity tests**. First-pass scan responses measure stages 1–5 and return null for stages 6–9; full analysis/job results measure all nine stages.

The scanner must report counts as measured funnel stages, not marketing claims. A discovered identity is not necessarily a verified exchange market, a liquid pair, an analyzed asset, or a final-verified research setup.

## Required response shape

```json
{
  "coverage_contract": {
  "scan_id": null,
  "state": "synchronous_not_persisted",
  "started_at": null,
  "completed_at": null,
  "provider": "binance_spot",
  "requested_limit": 10000,
  "coverage": {
    "1_discovered_global": {"count": null, "source": "coinlore", "measured_at": null},
    "2_verified_identity": {"count": null, "method": "validated_unique_provider_identity", "measured_at": null},
    "3_mapped_to_exchange_market": {"count": null, "exchange": "binance_spot", "method": "exchange_info_trading_market", "measured_at": null},
    "4_valid_trading_pair": {"count": null, "quote_asset": "USDT", "filter": "TRADING_and_not_delisted", "measured_at": null},
    "5_liquidity_passed": {"count": null, "min_quote_volume_24h_usd": 1000000, "measured_at": null},
    "6_complete_candles": {"count": null, "timeframes": ["15m", "1h", "4h", "1d"], "min_candles": 200, "measured_at": null},
    "7_successfully_analyzed": {"count": null, "shortlist_cap": 500, "measured_at": null},
    "8_passed_final_verification": {"count": null, "fresh_refetch": true, "verification_exchange": "binance_spot", "measured_at": null},
    "9_eligible_research_setups": {"count": null, "eligibility_gate": "signal_eligible_true", "measured_at": null}
  },
  "signals": {"BUY": null, "SELL": null, "HOLD": null, "NO_TRADE": null, "INSUFFICIENT_DATA": null},
  "decision_denominator": 0,
  "decision_scope": "final decision stage not run",
  "request_budget": {"used": null, "limit": null, "weight_used": null, "weight_limit_per_min": null},
  "duration_ms": null
  }
}
```

Nulls above are intentionally unknown/unmeasured values, not zero. The live scanner has not been run; CI fixtures verify accounting logic only.

## Implemented measurement semantics

- Stage 1 is raw CoinLore catalogue rows; stage 2 is the validated unique identity count after invalid rows and duplicate IDs are reconciled.
- Stage 3 counts unique non-ambiguous asset symbols with a matching Binance Spot TRADING market for the selected quote asset. Stage 4 counts unique fresh identities with a valid market and matching ticker.
- Stage 5 counts unique assets passing positive last-price, quote-volume and optional market-cap thresholds. If multiple venue pairs map to one asset, the highest-liquidity pair is retained for downstream analysis; pair and unique-asset counts are separately retained.
- Stage 6 requires all three timeframes to have at least 200 validated completed candles. Stage 7 requires a recorded technical result with validated data. Stage 8 requires a successful independent same-venue candle refetch, fresh trade, and valid conditional scenario. Stage 9 requires `signal_eligible is True`; the current scanner deliberately emits false, so eligible research setups remain zero.
- `signals` summarizes one aggregate decision across up to three final-verification candidates. `decision_denominator` and `decision_scope` make clear it is not a per-asset signal tally.
- Request-weight and budget fields remain null until measured from provider response headers or a documented estimator.
- First-pass scan responses set stages 6–9 to null; full analyze/job responses emit measured counts. Job results include the job ID when available, but local SQLite state is only durable on a configured persistent volume.

## Enforcement rules

1. Each stage count must be a non-negative integer; booleans are invalid.
2. Counts must be monotonically non-increasing from stage 1 through stage 9.
3. Every stage must carry a source, method, or explicit measurement definition and timestamp.
4. Stage 1 means identities discovered from the named catalogue. It must never be described as coins monitored, screened, analyzed, or tradable.
5. Stage 6 counts unique assets for which all required timeframes have the minimum number of completed, valid candles. It is not a count of individual candles.
6. Stage 7 counts unique assets for which the analysis pipeline completed with a recorded outcome. It must not be inferred from shortlist length.
7. Stage 8 counts unique assets whose independent final verification completed successfully. A failed or unavailable refetch does not pass.
8. Stage 9 counts only setups for which the actual publication eligibility gate is true. A directional `BUY`/`SELL` label alone is insufficient.
9. If every analyzed asset receives exactly one mutually exclusive decision, signal totals must equal stage 7. If that invariant is not true for the implementation, expose the decision denominator and explain the difference rather than forcing the counts to reconcile.
10. Request-weight values must be measured from provider responses or a documented estimator. Do not report a guessed Binance weight as observed usage.

## Monotonicity regression

The implemented helper validates monotonicity at runtime and the tests use the following equivalent invariant:

```python
def assert_coverage_funnel_is_monotonic(coverage):
    keys = [f"{index}_{name}" for index, name in enumerate((
        "discovered_global",
        "verified_identity",
        "mapped_to_exchange_market",
        "valid_trading_pair",
        "liquidity_passed",
        "complete_candles",
        "successfully_analyzed",
        "passed_final_verification",
        "eligible_research_setups",
    ), start=1)]
    previous = None
    for key in keys:
        value = coverage[key]["count"]
        assert isinstance(value, int) and not isinstance(value, bool)
        assert value >= 0
        if previous is not None:
            assert value <= previous, f"{key} count {value} exceeds prior stage {previous}"
        previous = value
```

Regression tests in `tests/test_scan_coverage.py`, `tests/test_universe_scanner.py` and `tests/test_universe_api.py` validate counting, monotonicity, deduplication, timestamps and final-verification semantics on deterministic fixtures. They do not prove real provider coverage; a live scan remains blocked by provider permission flags and has not been run.


## 2026-12-26 exact-head scanner verification

- PR #143 branch was reconciled with current main using merge commit 61d15659b5cbfae79ba71d07e4695287a994cf2e; current feature head before this documentation update is 94023d8c5ee5af7fd475594507468427b3957ecb.
- Both exact-head Actions runs 51895919891 and 51895914209 passed: 361 backend tests passed (5 deprecation warnings), 28 frontend regressions passed (0 failed), and app.js syntax validation passed.
- The scanner now emits measured nine-stage coverage, deduplicates candidates by asset identity, records complete final candle-refetch status, and applies no-store to all /api/v1/scanner responses.
- No live provider scan has been run; provider flags remain disabled. SQLite job state is not durable on Render Free's ephemeral filesystem without an owner-authorized persistent volume.
- The project repository is public; private memory storage remains blocked until a separate private repository is created by the owner. No secrets, paid resources, merge or deployment were created.


## Final exact-head CI checkpoint — 2026-12-26

- Latest documented scanner feature head: 74e4fe252f7d6265074b6f79d98927f711c5a99d.
- Actions runs 51896087946 and 51896083086 both passed: 361 backend tests passed, 5 non-blocking deprecation warnings; 28 frontend tests passed, 0 failed; app.js syntax check passed.
- The latest tested head includes the coverage contract, unique-asset deduplication, scan completion timestamps, fresh candle-refetch completeness, SQLite job-ID propagation, no-store middleware and the documentation updates.
- No real provider-backed 10,000-asset scan was run; provider flags remain disabled. SQLite durability still requires an authorized persistent volume. Private AI memory remains blocked until a separate private repo exists.
