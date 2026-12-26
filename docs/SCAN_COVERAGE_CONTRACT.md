# Scan coverage accounting contract

Status: **DEFERRED — reporting contract/template only; not emitted by the scanner API in PR #142**.

The scanner must report counts as measured funnel stages, not marketing claims. A discovered identity is not necessarily a verified exchange market, a liquid pair, an analyzed asset, or a final-verified research setup.

## Required response shape

```json
{
  "scan_id": null,
  "state": "synchronous_not_persisted",
  "started_at": null,
  "completed_at": null,
  "provider": "binance_spot",
  "requested_limit": 10000,
  "coverage": {
    "1_discovered_global": {"count": 0, "source": "coinlore", "measured_at": null},
    "2_verified_identity": {"count": 0, "method": "validated_unique_provider_identity", "measured_at": null},
    "3_mapped_to_exchange_market": {"count": 0, "exchange": "binance_spot", "method": "exchange_info_trading_market", "measured_at": null},
    "4_valid_trading_pair": {"count": 0, "quote_asset": "USDT", "filter": "TRADING_and_not_delisted", "measured_at": null},
    "5_liquidity_passed": {"count": 0, "min_quote_volume_24h_usd": 1000000, "measured_at": null},
    "6_complete_candles": {"count": 0, "timeframes": ["1h", "4h", "1d"], "min_candles": 200, "measured_at": null},
    "7_successfully_analyzed": {"count": 0, "shortlist_cap": 10, "measured_at": null},
    "8_passed_final_verification": {"count": 0, "fresh_refetch": true, "verification_exchange": "binance_spot", "measured_at": null},
    "9_eligible_research_setups": {"count": 0, "eligibility_gate": "signal_eligible_true", "measured_at": null}
  },
  "signals": {"BUY": 0, "SELL": 0, "HOLD": 0, "NO_TRADE": 0, "INSUFFICIENT_DATA": 0},
  "request_budget": {"used": null, "limit": null, "weight_used": null, "weight_limit_per_min": null},
  "duration_ms": null
}
```

Zeroes above are placeholders in this template, not observed scanner results. Unknown/unmeasured values must be `null`, not zero.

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

Once the API emits this contract, add a test equivalent to:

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

Do not add this test against fabricated fixture counts and call it runtime coverage validation. The API must first emit measured stage counts with provenance.
