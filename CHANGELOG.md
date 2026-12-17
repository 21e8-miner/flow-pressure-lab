## 0.7.0 — December 17, 2026

- Located Tier1's live Solactive SUPA500 NTR index (ISIN DE000SL0WXW4, RIC .SUPA500N), with December 2, 2026 live start.
- Added provenance-linked named-stock fund-to-fund rotation exposure computation and interactive scenario report from genuine December 16 issuer/distributor weights; no invented transactions.
- Added live-only NTR comparison interface that declines to estimate tracking error on too-short series and refuses missing index levels.
- Retained the legacy EWMA and historical pressure diagnostics as falsification baselines.

## v0.6.0 — November 20, 2026

- Reconstructed BOGL and BGLH objectives, exposure measures and research inputs from the new preliminary SEC filing, clearly separated from unverified proprietary parameters.
- Added issuer-derived 8-fund October 30 observations, a leverage-reset/creation-exposure decomposition, and an 86-session backfilled proxy-vs-next-return falsification analysis.
- Detected a retroactively adjusted QID October share-count basis around the November 19 reverse split; included source hashes and a regression test.
- Added publication-aware partial passive-ownership estimates and an opt-in SEC amendment scanner that matches fund names inside the multi-series trust.
- No live Tier1 ETF history, alpha claims, observed stock trades, or hypothetical investment returns added.

## 0.5.0 — Official-source acquisition and observed flow forecast test

- Added official SEC ticker/companyconcept share-count acquisition with raw-response SHA and filing clock.
- Added SEC N-PORT quarterly ZIP acquisition and filtered extraction of named fund positions, without guessing tickers or publication timestamps.
- Added third-party mirrored ProShares historical NAV/share ingestion, clearly separated from issuer-direct feeds.
- Added a fixed-rule one-session EWMA-versus-zero evaluation and eight authentic, provenance-linked July–October 2026 mirror results. Seven of eight EWMA RMSEs were worse than zero change; not a trading-return test.
- Retained configured HTTP User-Agent and point-in-time gating; previous algorithm and optimizer were not retuned to fit the new result.

# v0.4 — 2026-11-07

- Added point-in-time SEC common-share-count ingestion and as-of disclosure gates; distinguishes observed share-count change from daily share issuance or stock-compensation sales.
- Added complete historical total-return/market-cap panel builder with strict refusal of partial benchmark histories.
- Added walk-forward out-of-sample expected-return tests against momentum, size, ADV/turnover and sector controls; optional flow×momentum, flow×issuance and flow×short-interest interactions.
- Added next-session expected-return optimization with measured covariance, risk/sector/position constraints, assumed trading costs and optional dollar-ADV participation limit.
- Fixed nonempty string corporate-action flags and made fund-versus-holdings freshness independent.
- Added tests for publication clocks, unavailable labels, regression leakage, incomplete market caps, splits and portfolio constraints.
- Research findings and limitations: `docs/V04_EMPIRICAL_PLAN.md`.

# Changelog

## 0.3.0 — November 7, 2026

- Researched Tier1 Research's pre-existing institutional quant platform and 2024 model slides to reconstruct the plausible investment stack; explicitly separated primary disclosures from inference.
- Implemented signed square-root, realized-volatility-scaled flow-pressure diagnostics that require explicit market-transmission scenarios and real price/liquidity observations.
- Added historic-style max(short, long) realized-volatility control scenario with explicit AUM/target/cap and correct exposure drift arithmetic.
- Added nested fund look-through that keeps economic exposure separate from transactions; missing children and cycles fail.
- Added eight unit tests plus a detailed evidence-led `docs/REVERSE_ENGINEERING.md`; no new live alpha estimates.

## 0.2.0 — November 7, 2026

- Introduced an observed holdings-growth attribution report and interactive dashboard.
- Enforced explicit timezone offsets for exact publication timestamps and conservative date-only disclosure availability.
- Stopped portfolio construction when annualized tracking error cannot be measured from aligned historical prices.
- Added optional portfolio capital and ADV participation limits, with a clearly labeled execution-capacity ceiling.
- Added benchmark coverage audit, fund-concentration diagnostic, and trailing momentum alignment.
- Corrected issuer-held equity weight denominators to use same-day fund net assets where ProShares NAV and share counts match.
- Corrected turnover for market-drifted holdings; incomplete backtest sessions no longer produce compounded performance or IR.
- Added explicit-parameter CTA and volatility-targeting index-equivalent demand scenarios.
- Added unit tests for input release times, missing risk data, fund asset mix, liquidity bounds and incomplete backtests.

## 0.1.0 — November 6–7, 2026

- First issuer-flow prediction model, portfolio optimization, forward-return research framework and source-labeled observation dashboard.
