# PR #145 signal identity and navigation fix

Date: 2026-12-26

## Finding

The coin detail drawer previously selected the Binance research pair using the selected asset ticker alone. A fabricated CoinLore asset with symbol SOL could therefore request the real Solana SOLUSDT signal. Signal request failures were also converted into a synthetic HOLD state, conflating unavailable data with a valid no-opportunity report. The drawer's capture-phase click handler intercepted links nested in asset rows and prevented native navigation.

## Fix

- Require the requested numeric CoinLore ID to equal the provider quote ID.
- Require the canonical provider name and symbol to match the explicit supported identity map (BTC/Bitcoin, ETH/Ethereum, BNB/BNB, XRP/XRP, SOL/Solana).
- Confirm that the CoinLore directory search returns the exact ID/name/symbol tuple before requesting the Binance pair. A truncated 20-result search fails closed.
- Verify the signal API response symbol matches the requested pair.
- Render identity lookup and signal request failures as UNAVAILABLE, never as synthetic HOLD.
- Preserve native anchor/interactive-element behavior and modified/new-tab clicks in the capture-phase row handler.

## Regression coverage

Frontend tests cover the unrelated-token/SOL spoof, mismatched provider ID/name, exact identity when a different asset shares the ticker, truncated provider search, unavailable-vs-HOLD semantics, and native link/keyboard behavior.

## Verification status

The frontend tests are added but have not yet been executed on this branch. The branch is named under `feat/` so the repository's existing push-triggered test workflow can run. No merge or deployment has occurred.
