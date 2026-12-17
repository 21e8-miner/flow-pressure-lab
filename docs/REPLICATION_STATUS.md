# Replication status — Flow Pressure Lab v0.3

Prepared November 7, 2026. This replicates publicly described **components** of Michael Green's passive-aware approach, not its proprietary trading rules or claimed performance.

| Claim to establish | What is observable now | Current status |
|---|---|---|
| ETF primary creations | Official daily NAV and shares outstanding, when downloaded and split-reviewed | Adapter available; real historical dataset **not obtained** in this container |
| Forecastable next fund creations | Historical creation-rate EWMA versus zero-flow baseline | Working evaluation code; **no empirical forecast skill yet** |
| Underlying stock demand | Issuer holdings × projected fund creations | Working exposure-equivalent proxy; not executed purchases |
| Exposure versus liquidity | Predicted dollars / real 20-day stock-dollar ADV | Code available; no complete dated market price panel bundled |
| Macro systematic flows | Explicit CTA, volatility-targeting and leveraged-reset scenario formulas | Scenario engine; **not fund positions or actual flows** |
| Stock counterparty / issuance | Equity issuance, employee sales, dealer/AP absorption | **Not observed**; cannot infer impact from gross fund demand |
| Benchmark-like portfolio | Sector-neutral long-only tilts, ±35bp per name, 1% measured ex-ante TE limit | Working; blocks missing coverage/risk; not an investable recommendation |
| Trading capacity | Optional AUM and max daily ADV participation | Upper-bound constraint only; does not model impact or market depth |
| Forward incremental alpha | Backtest and daily cross-sectional regressions | Requires genuine point-in-time historical funds/holdings/price data |
| Verified live returns and 1% alpha claim | None | **Not established** |

## Latest existing observation sample

`examples/observed_flows_2026-11-03.csv` is 13 selected securities from TickerInside's issuer-derived November 3 extract. It is not an ETF portfolio or representative universe. Calculating raw minus growth-adjusted holding-value change yields 5 sign reversals and +$471,795,107 summed arithmetic growth component over the **selected names only**. No stock returns, market sizes, trading volumes, AP inventories or new alpha forecasts are asserted.

## Main decision gates

1. Run `flowlab capture-proshares NOBL` on a networked host and verify the source file's original dates, split history and NAV-to-shares-to-AUM reconciliation. Do this separately for each fund. Do **not** use the same snapshot for multiple historical days.
2. Run `flowlab evaluate-creations`. If a transparent baseline cannot beat a no-creation forecast out of sample, there is no evidence yet of useful future fund-flow predictability.
3. Capture genuine dated complete index constituents and total-return stock prices. Run `flowlab audit --asof DATE` before `flowlab signal`. Refuse incomplete benchmarks rather than silently setting missing scores to zero.
4. Test forward stock returns against momentum, sector, size and market-liquidity controls. Current regression omits genuine dated market cap, so it cannot claim alpha independent of size.
5. Require realistic costs, turnover and capacity, independent future-period holdouts and a complete-session out-of-sample P&L before considering client money.

## Why this could fail even when Green's mechanism is correct

- ETF shareholders may trade on an exchange without causing a primary creation or an underlying stock trade.
- Predictions may be mostly priced before fund holdings or shares outstanding become publicly available.
- A high-demand stock may issue stock or experience employee-related selling at precisely the point predicted index demand rises.
- Large-cap trend and index weight may explain much of a nominal flow factor without unique alpha.
- Long/short trend models can flip from equity hedge to equity participation across regimes; negative structural correlation is not guaranteed.
- A statistically positive stock-return response can disappear after turnover, dividends, spread, market impact and taxes.

All packaged tests are deterministic synthetic-fixture checks. They validate arithmetic and control behavior, **not market outcomes**.

## New v0.3 validation boundary

The `impact-scenario`, `legacy-volcontrol`, and `lookthrough` modules have passed unit tests against synthetic fixtures. There is still **no** verified live empirical stock-impact coefficient, net alpha estimate, or documented T1A proprietary portfolio. The new report in `docs/REVERSE_ENGINEERING.md` identifies underlying historical Tier1 source materials and separates confirmed statements from architectural hypotheses. An in-kind ETF creation does not establish a new lit-market stock purchase.
