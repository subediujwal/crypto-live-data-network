# Market Data Contract

This contract describes the normalized source data currently exposed by the API. It does not imply that all planned feeds are connected.

## Required provenance

| Field | Meaning |
|---|---|
| `exchange` | Venue identifier, e.g. binance or coinbase |
| `symbol` | Venue-native trading pair |
| `source` / `source_url` | API/feed endpoint |
| `source_timestamp` | Source event timestamp, when actually supplied |
| `received_at` | Time received by this service |
| `data_status` | Explicit source/data state |
| `live_verified` | True only when source event freshness and validation pass |

## OHLCV candles

`GET /api/v1/candles/{symbol}?interval=1m&limit=100` returns venue-specific candles with:
- UTC `open_time` and `close_time` candle boundaries
- Open, high, low, close, base volume and quote volume
- Trade count and taker-buy volumes
- `is_closed` derived by comparing the candle close boundary with service receipt time

Binance kline open/close timestamps identify candle boundaries; they are not timestamps of the latest trade or proof that the endpoint response is current. Therefore the API labels the result `timestamped_candles` and keeps `live_verified=false`. An in-progress candle can change until its close boundary.

The endpoint accepts Binance Spot intervals and limits requests to 1–500 records. It does not silently substitute another venue.

## Freshness and status

Receipt time is ingestion metadata, not an exchange event timestamp. Freshness thresholds must be endpoint-specific and should not be inferred from candle boundaries alone. Missing source event times remain null.

## Aggregates

Cross-exchange comparisons must retain each venue's observation and timestamp. Any derived aggregate must state its method, sample size, venues included/excluded, and calculation time.
