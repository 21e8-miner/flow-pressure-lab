# v0.4: isolating a tradeable marginal-flow effect

Research cutoff: 2026-11-07. This project is not affiliated with Tier1 Alpha, and none of its expected-return coefficients have been validated on real stock-level history.

## What is actually disclosed

- Green describes tracking about 4,000 funds, reconstructing CTA, volatility-control and risk-parity responses, mapping fund and systematic demand to securities, and deploying low-tracking-error tilts. See the November Excess Returns transcript: https://excessreturnspod.substack.com/p/full-transcript-mike-green-on-passive-04a
- Tier1 describes measurement, transmission and portfolio construction as separate research layers: https://www.t1acapital.com/
- The October 27 Form D identifies Michael Green and Craig Peterson among the management of Tier1 Alpha Asset Management: https://www.sec.gov/Archives/edgar/data/2161464/000216146426000001/xslFormDX01/primary_doc.xml
- FormDSignal's Nov. 2026 IAPD feed reports Tier1 Alpha registered Nov. 2 (CRD 344870, 801-137651). Tier1's website still contains older unregistered status language. Verify directly via IAPD before treating adviser status as definitive: https://adviserinfo.sec.gov/firm/summary/344870

## Hypothesis to falsify

Does expected **security-level marginal demand**, conditional on known market cap, trading turnover, momentum and industry, predict *future total-return excess performance* after a realistic delay?

Do issuer share-count changes and published short-interest positions alter that relationship? These are interaction hypotheses, not claims that we have measured net supply or actual short-covering transactions.

Relevant evidence:

1. Sammon and Shim (2026), *Who Clears the Market When Passive Investors Trade?* Corporate share supply responds to index-fund demand; the mechanism is largely equity compensation. It is documented at quarterly frequencies, **not a daily dealer/issuer order book**. https://doi.org/10.1093/rfs/hhag032
2. Deng and Sammon (2026), *Passive Flows and the Limits to Arbitrage*. Passive inflows affect the short legs of accounting anomalies disproportionately; short covering appears relevant. https://ssrn.com/abstract=6814061
3. Unterberg (2026), *Passive Flows, Active Woes*. Relative active-fund performance can suffer persistent headwinds when passive fund demand is neglected. https://ssrn.com/abstract=6902444
4. Bandyopadhyay (2026), *Does Price Pressure Reverse?* Some evidence for price pressure; subsequent reversal is much less robust across alternative specifications. This is a working paper, not a known, settled trading rule. https://ssrn.com/abstract=7427960

## New implementable test

`build-alpha-panel` constructs one-session, **next-close** total-return labels only when all benchmark names, their market caps, historical total-return prices, ETF creations, dated holdings and dollar-ADV are present. It refuses missing observations instead of rescaling a partial benchmark.

`alpha-evaluate` trains two models on the *same* past observations:

- **Control model:** prior 20-session return, log market capitalization, log 20-session dollar ADV, dollar-ADV/market-cap turnover, and sector fixed effects.
- **Flow model:** identical controls plus ETF creation-equivalent flow pressure. The optional flow×momentum, flow×net-share-change and flow×short-interest interactions are separately switchable; one interaction alone is not a proven enhancement.

Only training observations with **label exit dates strictly before** the next test signal are eligible. An additional signal-date embargo is imposed. Regression normalization is learned from the training window, never the held-out test period. Results compare out-of-sample Spearman rank information coefficients and top-versus-bottom quintile spreads against the control model. These spreads are **gross, not a tradeable portfolio**.

`alpha-optimize` accepts predictions from the walk-forward fit as *next-session decimal excess returns*. It estimates covariance from a real total-return series and solves a long-only, sector-neutral, tracking-error- and position-constrained portfolio with a user-specified dollar-ADV participation limit, plus transaction-cost and risk penalties. Its output is a research scenario; an OOS forecast is not independently validated alpha, and cost estimates exclude market impact, taxes and borrow.

## Required data (none substituted)

| File | Minimum required real records | Clock |
|---|---|---|
| fund_days.csv | Official daily NAV and shares outstanding per fund | Publication timestamp or next session |
| holdings.csv | Historical ETF constituent weights, not today's snapshot repeated backwards | Original as-of and actual release date |
| benchmark.csv | Complete historical benchmark constituents/weights/sector | Original as-of and actual release date |
| prices.csv | Daily close, volume, **historical market_cap_usd**, and **total_return_close** | As-of signal close and subsequent total-return labels |
| SEC share snapshots, optional | SEC CompanyFacts common-share-count observations | Original EDGAR filing date; earliest permitted signal day is one day later |
| Short-interest positions, optional | Exchange/FINRA *positions* and release date, not daily short-sale volume | Settlement date AND dissemination date; exclude same release day without a time-of-day timestamp |

SEC CompanyFacts API: https://www.sec.gov/search-filings/edgar-application-programming-interfaces

Nasdaq short-interest: https://nasdaqtrader.com/Trader.aspx?id=ShortInterest . Nasdaq says the public positions are released twice monthly **after 4 PM ET**. A current FINRA proposal may change future reporting; do not silently assume it has taken effect.

Twelve Data daily close/volume in earlier versions **does not alone provide** a verified dividend-adjusted total-return history or historical market caps. The new panel builder intentionally stops until these fields are sourced.

## Evaluation sequence

1. Archive actual issuer files with source URL, retrieval timestamp, publication date, and file hash. Record splits, distribution factors and benchmark constituent revisions.
2. Establish the zero-creation forecast baseline and predictability of dated fund flows. Reject persistently worse-than-zero models.
3. Build a sector-complete, point-in-time history with adjusted total returns and genuine capitalization. Audit sample exclusions before inspecting returns.
4. Pre-register horizons (e.g. one session and one calendar month) and the initial feature sets. **The shipped model currently tests only next-close-to-following-close one-session returns.** Do not extrapolate to a month.
5. Compare flow against controls, compute net active portfolio turnover and realized transaction-cost estimates, and use untouched rolling windows.
6. Break results down by market regime, short-interest quantile and supply proxy. Quantify data gaps and benchmark tracking error. Do not report a full-history Sharpe when valid sessions are missing.
7. If the out-of-sample incremental effect survives, run broker-independent shadow execution and compare forecast fills against actual VWAP/arrival-price benchmarks before live capital.

## Open research risks

- Fund creations are a **receipt**, not proof of newly executed equity orders.
- The SEC share-count feature is a disclosure-lagged **net outstanding-share change**, not shares sold during the signal's return horizon. Splits/mergers and multi-class changes complicate it; major jumps are flagged.
- Reported short interest is a delayed **position**, not daily short-covering activity. A short-sale-volume series is not a substitute.
- Corporate issuance may offset passive demand over months while passive price pressure affects stock prices over days. Subtracting an ex-post quarterly issuance number from a next-day ETF flow would mix horizons and leak data.
- Market capitalization, dollar ADV and turnover are related. The control model uses all three to prevent relabeling an ordinary size/liquidity factor as passive alpha.
- Publication-date archives may not reproduce exactly what an investor could observe historically (retroactive revisions, corporate actions, exchange close times).
- A strong in-sample t-stat does not establish after-cost edge. Multiple model variants and regime choices create selection bias.
- The strategy's next-close entry may miss immediate demand pressure; it deliberately avoids inventing same-day intraday fills.

## Status

**Code implemented and unit-tested. Live issuer download and historical return/capitalization backtest not completed:** the container cannot resolve external domains. No real, net-of-cost stock-level alpha, factor t-stat or portfolio recommendations have been generated.
