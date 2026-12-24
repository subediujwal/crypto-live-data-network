# Market Data Contract

The API returns venue-specific records. Planned sources or features are not represented as active until integrated and tested.

## Provenance
| Field | Meaning |
|---|---|
| `exchange` | Venue identifier |
| `symbol` | Venue-native pair/product identifier |
| `source` / `source_url` | API/feed source |
| `source_timestamp` | Source event time, only when actually supplied |
| `received_at` | Local service receipt time |
| `timeframe` | Candle interval or granularity |
| `data_status` | Explicit state such as unverified or timestamped_candles |
| `live_verified` | True only after event freshness and validation rules pass |

## Binance
- Price: `GET /api/v1/prices/{symbol}`. The ticker response has no source event timestamp, so the response remains `unverified`.
- Candles: `GET /api/v1/candles/{symbol}?interval=1m&limit=100`. UTC open/close times are candle boundaries in the exchange payload. They are not latest-trade timestamps.
- Supported intervals follow Binance Spot klines; limit is 1–500.

## Coinbase
- Candles: `GET /api/v1/candles/coinbase/{product_id}?granularity=ONE_MINUTE&start={unix_seconds}&end={unix_seconds}`.
- Native product example: `BTC-USD`.
- Supported granularities: ONE_MINUTE, FIVE_MINUTE, FIFTEEN_MINUTE, THIRTY_MINUTE, ONE_HOUR, TWO_HOUR, FOUR_HOUR, SIX_HOUR, ONE_DAY.
- Maximum requested window is 350 buckets. `start` identifies each candle's bucket opening timestamp in Unix seconds; the close boundary is calculated from granularity. Neither represents latest-trade event time.

## Analysis
`GET /api/v1/analysis/binance/{symbol}?interval=1h&limit=100` returns indicators and methodology for the exact candle window used. It is descriptive, not predictive or a trading recommendation.

## Status and aggregates
Receipt time is ingestion metadata. Missing event timestamps remain null. Current responses do not claim live verification. Cross-exchange aggregation is not implemented; future aggregates must disclose method, included/excluded venues, time alignment, sample size and calculation time.
