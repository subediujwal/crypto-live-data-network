# Exchange Data Provider Terms and Technical Suitability Review — 2026-12-26

## Decision

**No additional exchange source is cleared for this hosted ChatGPT-facing service based on the public terms reviewed.** Keep the existing provider gates default-off. This is a conservative engineering screen, not legal advice. The project should obtain written confirmation from each provider before the service stores, hosts, or exposes their market data to ChatGPT.

## Provider assessment

| Provider | Technical fit | Public terms found | Engineering disposition |
|---|---|---|---|
| Binance Spot / USD-M Futures | Existing adapter supports ticker, recent trade, OHLCV and futures research, but Binance currently returns restrictions in the owner's evidence. | API Market Data Terms v1.0 updated 2026-12-04; section 4.3 lists hosting datasets and derivative real-time/historical feeds among restricted acts. Section 3.3 says stricter obligations apply where both terms/license impose requirements. | Disabled by default using BINANCE_DATA_ACCESS_ENABLED=false. Request written clarification specifically for a non-commercial, private hosted research API queried by the owner through ChatGPT. |
| Coinbase Market Data | Existing trade/candle adapter is incomplete for this purpose and the current project does not require another Coinbase path. | Market Data Terms updated 2026-08-07, section 3 use restriction prohibits use of Market Data or permitting third parties to use it to develop, train, validate, benchmark, or operate AI/ML models, chatbots, agents or other automated systems, including generative and non-generative systems. | Keep COINBASE_DATA_ACCESS_ENABLED=false. It is not suitable for this AI-assisted data pipeline without explicit written authorization. |
| OKX | Public REST APIs technically expose candles, recent trades, depth, funding and other market information. | API Agreement (last updated 2026-07-28 in the official page): section 9.4 restricts market data to personal non-commercial trading/account management and prohibits publishing, displaying, redistributing or otherwise making data available to third parties without written consent. The same limits apply to unauthenticated public endpoint data. | Do not add/enable as a fallback. Explicitly not a workaround for Binance restrictions. |
| Gemini | Public API offers unauthenticated market data. | Market Data Agreement dated 2025-10-12 permits personal/internal informational and market analysis use, but prohibits distributing/redistributing/disseminating data to any party for any reason unless the user qualifies under its OEMS program/agreements. | Do not host or provide through the ChatGPT-facing API without a written redistribution/AI-use agreement. |
| Kraken | Strong technical candidate: public REST OHLCV and trades are unauthenticated; public WebSocket can stream trade-triggered ticker updates. REST guide documents 720 completed candles plus current candle and up to 1,000 trades per call. The supported REST candle minute intervals include 60 and 240; no direct 360-minute candle is documented, so 6h would need to be built from validated 1h candles. | Current Global Terms (last updated 2026-12-02) say platform content may be used only for the user's own benefit, other uses need prior permission, and restrictions prohibit making Our Content available to third parties or developing third-party applications that interact with it without prior written consent. A legacy API guide also says prior permission is required for certain non-personal commercial uses. | Best technical candidate to ask, not cleared. Contact marketdata@kraken.com and ask specifically whether private, non-commercial, server-side polling/storage and ChatGPT access by the owner are allowed. Public endpoints do not themselves grant redistribution rights. |
| Bitstamp | Public REST API plus WebSocket API; current public API page documents real-time WebSocket and request-rate policies. Pair coverage for the required five assets has not been validated. | Official API page directs companies seeking commercial use to partners@bitstamp.net for a data-license agreement and describes redistribution rights under that commercial licensing path; it does not clearly grant this private hosted non-commercial/AI use. | Candidate for written clarification only. Ask whether private owner-only hosted storage/API access used with ChatGPT is permitted without a paid/commercial data licence, and what attribution/retention terms apply. |

## Why public endpoints are not enough

Unauthenticated access answers how to connect, not what downstream use is licensed. Public endpoint availability, no API key, free request limits, and non-commercial intent do not independently grant rights to host, redistribute, display to another service, or use data in an AI workflow. The service must respect both access/rate controls and provider terms.

## Technical source notes

- Kraken docs: public REST OHLC, Trades and Depth are available without authentication. The published guide describes up to 720 completed candles plus the current candle, and up to 1,000 trades per call; it recommends conservative per-IP pacing (about 1 second for OHLC and 1–2 seconds for Trades). The trade response provides event timestamps and pagination cursor. 6h bars can potentially be aggregated from verified 1h bars after permission and complete-boundary validation.
- Kraken public WebSocket docs: unauthenticated market-data feeds are available at wss://ws.kraken.com/; the ticker channel can emit updates on each trade event. No connection was made for this review.
- Bitstamp API docs: default published limits include 400 requests/second and a 10,000-request threshold per 10 minutes; real-time data is directed to WebSocket API. These are provider-published ceilings, not targets; any implementation must use much lower paced polling.
- No provider endpoint was called during this terms review and no new adapter was enabled. Technical fit is based on official documentation, not a live connectivity or symbol-coverage test.

## Owner/provider actions needed

1. Ask Binance for written confirmation that this exact non-commercial hosted/ChatGPT-access use is permitted under the current API Market Data Terms, including derived OHLCV/indicators and storage/retention.
2. Ask Kraken market data licensing (marketdata@kraken.com) for permission for owner-only hosted storage and API retrieval by ChatGPT, and whether the personal/internal-use allowance covers this arrangement.
3. Ask Bitstamp (partners@bitstamp.net) for equivalent permission and whether a no-cost non-commercial data licence or written exception exists.
4. Do not enable OKX, Gemini or Coinbase without explicit written exception/agreements that cover the exact downstream AI/hosting use.

## Official provider references

- Binance API Market Data Terms (PDF, v1.0, updated 2026-12-04): https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/357e770240217327e18cb0709bffb5012253c00efaa7b52eb96add4d2fdb99c9.pdf
- Coinbase Market Data Terms (last updated 2026-08-07): https://www.coinbase.com/legal/market_data
- OKX API Agreement: https://www.okx.com/en-us/help/okx-api-agreement
- Gemini Market Data Agreement: https://www.gemini.com/legal/market-data-agreement
- Kraken Global Terms (last updated 2026-12-02): https://www.kraken.com/legal/global-terms
- Kraken public historical-data guide: https://docs.kraken.com/exchange/guides/general/historical-data
- Kraken API support and licensing contacts: https://docs.kraken.com/home/support
- Bitstamp Public API: https://www.bitstamp.net/api/
