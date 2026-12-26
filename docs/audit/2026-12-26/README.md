# Audit archive

## Independent engineering audit — 26 December 2026

- [Full audit report](./INDEPENDENT_ENGINEERING_AUDIT.md)
- Reproduction scripts:
  - [Scanner and job-store audit](./scripts/audit_scanner.py)
  - [Backtest parity and candle-boundary audit](./scripts/audit_parity_backtest.py)
  - [Dashboard view visibility audit](./scripts/audit_views.py)

The report is a historical snapshot, not a statement of current repository or production status. Recheck current code, PR heads, CI, production and data-provider behavior before acting. The scripts require the matching historical checkout and dependencies described in the report; they use simulated exchange responses where indicated and are not live Binance tests.
