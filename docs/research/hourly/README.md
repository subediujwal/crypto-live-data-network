# Hourly research archive

This directory contains the latest eligible research snapshot, a bounded 24-entry history, and the latest archive-attempt status.

- `latest.json`: most recent eligible Binance Spot-only research snapshot.
- `history.json`: last 24 distinct successful/partial snapshots (newest last).
- `status.json`: latest workflow attempt, including failures. A failed attempt never overwrites the last-good report.

The publisher and archive format have been migrated from the New-research repository. Activation is intentionally pending consolidation with the existing `scripts/publish_hourly_research.py` and `.github/workflows/hourly-research.yml` workflow, to avoid two competing archive publishers. The intended operation is read-only and does not place orders or access exchange accounts.

**Source policy:** only rows whose request and candle-window venue are both Binance Spot are archived. Bybit fallback rows are excluded until their redistribution terms have been separately reviewed. Each report retains the source and timestamp metadata returned by the API.

**Freshness:** scheduled Actions can be delayed or skipped. Always inspect `generated_at`, `archive.published_at`, `status.json` and each source timestamp. The API cache can return an older report; the website computes age from `generated_at`, not from the cache age captured at publication time. The archive publisher rejects any report that does not include `completion_time_reference=exchange_server_time`, completed-candle-only confirmation, sufficient candle count and a completed close boundary.

This is non-commercial research only. Binance-derived content is attributed and subject to the applicable Binance API Market Data Terms and CC BY-NC-SA 4.0 requirements. No commercial redistribution, resale, paid signals or monetization is authorized.
