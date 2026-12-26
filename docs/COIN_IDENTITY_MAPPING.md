# Verified cross-provider coin identity map

This is an allowlist, not a ticker-to-pair inference rule. A mapping is eligible only
when the CoinLore numeric ID, CoinLore canonical name and symbol, CoinPaprika slug,
and Binance Spot USDT pair all match the same row.

| CoinLore ID | CoinLore name | Symbol | CoinPaprika slug | Binance Spot pair |
|---:|---|---|---|---|
| 90 | Bitcoin | BTC | btc-bitcoin | BTCUSDT |
| 80 | Ethereum | ETH | eth-ethereum | ETHUSDT |
| 2710 | Binance Coin | BNB | bnb-binance-coin | BNBUSDT |
| 58 | XRP | XRP | xrp-xrp | XRPUSDT |
| 48543 | Solana | SOL | sol-solana | SOLUSDT |

The same mapping is enforced in `app/web/coin-detail.js` and the coin-comparison
API's `app/analysis/coin_identity.py`. A provider slug is first resolved to its
exact CoinLore ID/name/symbol tuple. A pair is never formed by appending `USDT`
to an arbitrary ticker. Unknown or mismatched identifiers return
`asset_resolution_failed` / unavailable.

## Provenance

- CoinLore API documentation identifies Bitcoin as ID 90 and Ethereum as ID 80,
  and its assets examples list XRP as ID 58:
  https://www.coinlore.com/cryptocurrency-data-api
- CoinLore's BNB profile identifies Binance Coin as API ID 2710:
  https://coinlore.com/coin/2710
- CoinLore's Solana profile identifies Solana as API ID 48543:
  https://www.coinlore.com/coin/48543
- CoinPaprika's API documentation and common-ID list identify
  `btc-bitcoin`, `eth-ethereum`, `bnb-binance-coin`, `xrp-xrp`, and
  `sol-solana`:
  https://coinpaprika.com/api

The Binance pair names in this table are the explicit supported Spot USDT symbols.
The application still treats an exchange-side rejection or unavailable candle
request as unavailable; this table alone is not a live market-data assertion.


## Regression coverage

- Frontend verifies exact CoinPaprika slug → CoinLore ID resolution and then requires the same slug/ID/name/symbol tuple before returning a Binance pair.
- Backend comparison API accepts either exact provider identifier and asserts both resolve to the same CoinLore ID and Binance pair.
- Unknown identifiers and mismatched identities return `asset_resolution_failed` before provider requests are made.
- Keep the frontend allowlist and `app/analysis/coin_identity.py` rows synchronized; do not expand either list from symbol-only matches.
