# Binance USDⓈ-M Futures API

## Endpoint

`GET /api/v1/futures/{symbol}`

Example:

```bash
curl https://crypto-live-data-network-api.onrender.com/api/v1/futures/BTCUSDT
```

The endpoint uses Binance USDⓈ-M public REST market-data endpoints and requires no API key. It preserves the futures venue identity and does not blend these values with Spot observations.

## Returned components

| Field | Upstream endpoint | Meaning |
|---|---|---|
| `mark_price` | `GET /fapi/v1/premiumIndex` | Mark price, index price, last funding rate, next funding time and source timestamp. |
| `funding_history` | `GET /fapi/v1/fundingRate` | Historical funding events; up to 200 records per request to stay within the documented shared rate-limit band. |
| `open_interest` | `GET /fapi/v1/openInterest` | Current open-interest contract quantity and matching-engine timestamp. |
| `open_interest_history` | `GET /futures/data/openInterestHist` | One-hour history, latest 30 records by default. Binance documents only the latest month; periods with no trades may be omitted. |
| `basis_history` | `GET /futures/data/basis` | Perpetual futures/index basis, basis rate and annualized basis rate where supplied. |

The response carries a separate `data_status`, `source_timestamp`, `received_at` and `live_verified` where applicable for each component. Current mark price and current open interest are marked verified only when their source timestamps are within 30 seconds. Historical funding, open-interest and basis records are never labelled live.

## Deliberately excluded

- Top-trader long/short ratios require an API key according to Binance's endpoint documentation. The project does not request or store exchange API keys.
- The legacy all-market liquidation REST history endpoint is discontinued. The remaining force-order REST endpoint is account-specific; therefore this API does not claim complete public liquidation history. Public force-order WebSocket snapshots are not currently integrated and are not a complete event tape.
- No private account, balance, position, order or trading endpoints are used.

## Limitations

- Open-interest history covers only the latest 30 days and can contain gaps.
- Funding history is an event series, not a predicted funding rate.
- Mark price is a futures reference price, not the last traded Spot price.
- The current open-interest quantity and historical notional value are distinct fields and must not be mixed.
- If one endpoint fails, the API returns the other successful components with a partial/degraded quality state.

Official reference: [Binance USDⓈ-M Futures market-data REST API](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data).
