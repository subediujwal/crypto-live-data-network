# Market Data Contract

This document defines the minimum fields for future normalized observations. It is a design contract, not a claim that feeds are already connected.

## Required provenance

| Field | Meaning |
|---|---|
| `exchange` | Venue identifier, e.g. binance or kraken |
| `symbol` | Venue-native trading pair |
| `source` | API/feed endpoint or documented source identifier |
| `observed_at` | Source event/observation time, if supplied |
| `received_at` | Time received by this service |
| `status` | live, delayed, cached, fallback, unavailable, or degraded |
| `is_live_verified` | True only when freshness and source checks pass |

## Market values

Price, base/quote volume, bid, ask, order-book levels, and OHLCV fields must include units and their applicable timeframe. Missing values must be null or omitted according to the endpoint schema, never fabricated.

## Freshness

Freshness thresholds are source- and endpoint-specific. Each adapter must document its expected update cadence and stale threshold. The API must expose the threshold and measured age so clients can independently assess freshness.

## Aggregates

Cross-exchange comparisons must retain each venue's observation and timestamp. Any derived aggregate must state its method, sample size, venues included/excluded, and calculation time.
