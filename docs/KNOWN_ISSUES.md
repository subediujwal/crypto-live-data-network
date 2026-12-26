# Known Issues

## Private request-budget diagnostics

The `/api/v1/ops/request-budgets` endpoint is intentionally gated to private mode. It is an operational diagnostic surface, not a public API. Public deployments should use the documented health and data-quality endpoints; the private budget details are not exposed to unauthenticated visitors.

## Coin comparison coverage

Coin-vs-Bitcoin comparison is limited to exact, explicitly mapped CoinLore/CoinPaprika identities with Binance Spot USDT pairs. Unknown identifiers fail closed; a ticker is never used to guess a pair.

## Signal semantics

A conditional BUY/SELL research scenario is eligible only when all required completed-candle and fresh trade evidence gates pass. The scenario is not an order or an active instruction; execution remains disabled.
