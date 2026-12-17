# Flow Pressure Lab v0.7

**Live Shareable Scanner & Analysis:** https://21e8-miner.github.io/flow-pressure-lab/

## v0.7 — December 17, 2026: SUPA500 and fund-rotation reconstruction

Green has publicly identified a **live Solactive index** beginning December 2, 2026: **DE000SL0WXW4**, RIC **.SUPA500N**. Its webpage confirms modelled passive ownership and flow impact but does not supply constituent weights or a usable historical level feed in this environment. See [docs/V07_SUPA_AND_ROTATION.md](docs/V07_SUPA_AND_ROTATION.md).

The new `rotation-exposure` command calculates **named-stock portfolio exposure differences**, not ETF creations or executed stock trades. Included SPY/XLP/SOXX December 16 holdings are genuinely sourced, while the $50,000 transfers are explicitly hypothetical. It generates a self-contained interactive report.

```bash
python -m flowlab.cli supa-index
python -m flowlab.cli rotation-exposure --events examples/rotation_events_hypothetical.csv \
  --weights examples/rotation_weights_2026-12-16.csv --output-dir output
```

A separate `supa-compare` command is ready to evaluate independently obtained daily net-total-return index levels against a matched benchmark, using **live observations only**. It does not include or invent any levels. The original research system and data remain intact.

## v0.6 — November 20, 2026 Tier1 filing and empirical diagnostics

This release adds the actual preliminary SEC filing constraints for **BOGL** (passive-aware U.S. large-cap equity) and **BGLH** (dynamic equity/managed futures), a documented 8-fund ProShares issuer-derived mirror sample, an 86-session retrospective next-day falsification test, a publication-aware passive-ownership module, a reverse-split integrity check, and an optional filing-amendment scanner for the multi-series SEC trust.

```bash
python -m flowlab.cli tier1-filing-report --output-dir output
python -m pytest -q
```

Open `output/v06_tier1_filing_flow.html`. Read [`docs/V06_TIER1_FILING_AND_FLOW_TEST.md`](docs/V06_TIER1_FILING_AND_FLOW_TEST.md) for source provenance, model assumptions, limitations and the planned BOGL/BGLH/Altis attribution framework. The current data supports **no claimed tradable alpha**. The eight ETFs are a partial sample, the prior mirror history can be retroactively split-adjusted, and all modeled reset demand is index-equivalent **theoretical exposure**, not observed stock trades.


A reproducible, **research-only** prototype of the investment idea Michael Green described in his November 2026 Excess Returns interview. This is **not** Tier1 Alpha's algorithm, an affiliated product, a verified factor, or an order-management system.

## v0.5: official SEC datasets and an empirical issuer-flow check

We recovered the official SEC CompanyFacts, bulk XBRL and quarterly N-PORT file links, and ProShares' original downloadable CSVs. The latest SEC N-PORT archive listed on November 7 was **2026 Q3**, with the archive internally comprising tab-delimited text tables, not ordinary CSVs. New fetch, SHA-256 provenance and extract tools are documented in [`docs/V05_DATA_ACCESS_AND_EMPIRICAL.md`](docs/V05_DATA_ACCESS_AND_EMPIRICAL.md).

We also accessed real *third-party-mirrored, issuer-derived* ProShares NAV and shares history for eight leveraged ETFs via GitHub. An elementary fixed EWMA creation-rate forecast lost to the zero-change forecast for seven of eight ETFs on July–October 2026 observations. The measured ratios, original mirrored Git blob hashes and last source-dated NAV/share rows are retained in `output/mirror_creation_evaluation_2026.csv` and `output/mirror_observed_2026-10-30.csv`. This is a genuine **forecastability check**, not a price-impact or investment-alpha backtest. The mirror needs issuer reconciliation.

```bash
flowlab official-sources
flowlab sec-sync --tickers AAPL,NVDA,MSFT,AVGO --data-dir data
flowlab nport-sync --quarter 2026Q3 --data-dir data
flowlab nport-extract --archive data/raw/sec_nport/2026Q3.zip --fund-name 'iShares Core S&P 500'
flowlab mirror-sync --funds UPRO,SPXU,SSO,SDS,TQQQ,SQQQ,QLD,QID --data-dir data
flowlab mirror-evaluate --start 2026-07-01 --end 2026-10-30 --span 5 --data-dir data
```

The container cannot resolve outbound DNS, so new official-source CLI downloads and the GitHub mirror ingestion adapter are schema-tested but **not end-to-end executed here**. The empirical result above was independently computed on GitHub-connected historical source content, rather than via the container's network. No unverified claim of market alpha is included.

## v0.4: test marginal-flow alpha, not a flow-score proxy

**Research design and sources:** [`docs/V04_EMPIRICAL_PLAN.md`](docs/V04_EMPIRICAL_PLAN.md). This version adds a full, dated test chain rather than assuming that ETF creations are a reliable expected-return forecast. None of the included observed issuer-flow rows is sufficient to run a stock-return alpha backtest.

```bash
# Historical issuer/market files must be genuine, dated and complete.
# prices.csv additionally requires historical market_cap_usd and total_return_close.
flowlab research-report
flowlab build-alpha-panel --start 2025-01-01 --end 2026-11-06 --data-dir data
flowlab alpha-evaluate --panel output/alpha_panel.csv --min-train-days 60 \
  --embargo-sessions 1 --momentum-interaction

# Optional disclosed share-count history (CIK must first be verified):
flowlab sec-shares --ticker AAPL --cik 320193 --output-dir output

# Experimental portfolio from model-produced held-out predictions:
flowlab alpha-optimize --predictions output/alpha_oos_predictions.csv \
  --prices data/prices.csv --asof 2026-09-01 --cost-bps 5
```

The `--asof` in the optimizer is a **historical example of CLI syntax**, not an asserted available research signal. `alpha-evaluate` refuses missing flow release clocks and future labels; the optional `--require-supply` and `--require-short-interest` flags require full, point-in-time auxiliary panels. No optional field is silently set to zero. The optimizer refuses unmeasured total-return covariance, reports assumptions and does not place orders.

**54 automated tests passed on synthetic fixtures.** There is **no independently validated real alpha, no actual trading, and no invented live issuer data** in the artifact. Source downloads remain blocked by DNS in the container.

## v0.3: reconstructing the likely *real* Tier1 architecture

**New research: [`docs/REVERSE_ENGINEERING.md`](docs/REVERSE_ENGINEERING.md).** The forensic comparison of Green's August/November interviews with Craig Peterson's Tier1 Alpha Research public 2024 slide deck finds that the team already modeled CTA, vol-control, dealer gamma, risk parity, retirement allocation and leveraged-fund demand. The new manager appears to be commercializing that existing research platform as stock-level, impact-aware, tracking-error-constrained equity exposures. This does **not** establish a specific proprietary formula or verified alpha.

Three new independent research operators (all require genuine recorded inputs; inputs in tests only are synthetic):

```bash
# With real dated fund_days.csv, holdings.csv, benchmark.csv, prices.csv:
flowlab impact-scenario --asof 2026-11-06 --transmission 0.5 --data-dir data
# Transmission fraction 0.5 above is an EXPLICIT SCENARIO ASSUMPTION, not an estimated fill rate.

# With real dated prices.csv and your specified scenario capital/target/cap:
flowlab legacy-volcontrol --ticker SPY --asof 2026-11-06 \
  --aum-usd YOUR_CAPITAL --target-vol YOUR_VOL --max-leverage YOUR_CAP --data-dir data

# With real parent/child dated fund holdings in the documented schema:
flowlab lookthrough --fund PARENT --holdings fund_of_funds.csv
```

`impact-scenario` produces a **volatility-scaled square-root pressure proxy**, not a fitted return forecast. `legacy-volcontrol` implements the higher of observed one-month/three-month volatility (21/63 sessions used as our approximations), not confirmed current Tier1 parameters or actual institutional orders. `lookthrough` measures economic security exposure, **not purchases**, to avoid double-counting the same retirement dollar as parent and child fund flow. All three operations prevent missing data from becoming fictitious values.

**Do not use existing observation CSVs for implied trading impact:** the 13-stock issuer-derived snapshot does not contain genuine, same-date stock-volume histories or all relevant fund exposures.

## Version 0.2: what changed

- **Publication-clock enforcement:** date-only `available_on` records are not treated as available before the close of that same day. Exact `published_at` records need explicit UTC offsets and are compared with 4 PM America/New_York, including daylight savings.
- **No unmeasured risk budgets:** portfolio construction now refuses to issue weights without at least 60 aligned historical return observations.
- **ADV participation / capital ceiling:** `signal --aum-usd X --max-participation Y` limits dollar trades relative to historical stock-dollar ADV. The capacity estimate is a *one-rebalance participation ceiling*, not a profitability/capacity forecast.
- **Correct ProShares denominator:** when downloading fund holdings, selected equity positions are divided by issuer NAV × outstanding shares from the *matching date*. Cash and derivatives cannot cause the identified equities to be mechanically renormalized to 100%.
- **Turnover drift and backtest gaps:** actual period returns now update position weights before the next turnover charge. Missing signal sessions invalidate cumulative returns and information ratios instead of silently chaining partial sessions.
- **Observation attribution:** the original 13-row November 3 selection now has raw, growth-adjusted and growth-component decompositions plus an interactive comparison page.
- **Momentum alignment / fund concentration:** complete signals report rank alignment with trailing momentum and the largest single-fund contribution per stock, without projecting returns.
- **Systematic index-equivalent model:** an independent CTA trend/vol-target scenario requires the caller to specify AUM, volatility target and leverage cap. No inferred industry AUM, no hypothetical observed trades.
- **Data readiness audit:** `audit --asof DATE` gives the exact input coverage and names missing from the benchmark.

**40 software tests pass** as of the November 7, 2026 local build. Tests use synthetic fixtures exclusively to verify calculation and error behavior; they do not establish a market alpha estimate. The original official-source download limitation remains.

## What is actually finished

| Component | Status | Verification |
|---|---|---|
| Independent analysis of Tier1's published framework | Complete | `docs/RESEARCH.md`, original interview, T1A site |
| Real, dated, selected ETF flow observations | Included | Thirteen securities from TickerInside's Nov. 3, 2026 issuer-derived disclosure; source credited |
| Interactive HTML diagnostic | Working | `output/observed_flow_dashboard.html` |
| Official ProShares NAV/share-count and holdings adapter | Implemented | Schema unit-tested; **not live fetched in this execution environment** |
| Official iShares IVV holdings snapshot adapter | Implemented | Schema unit-tested; **not live fetched in this execution environment** |
| Twelve Data daily price/volume adapter | Implemented | Requires user's existing API key; **not live fetched here** |
| ETF share-creation baseline forecast | Implemented | Unit-tested on explicitly synthetic fixtures; empirical accuracy **not measured** |
| Stock-level creation-equivalent pressure | Implemented | Requires real issuer data plus 20 trading sessions of prices/volume |
| Fully invested, sector-neutral small tilts | Implemented | Constraints unit-tested; **not an investment recommendation** |
| Annualized ex-ante tracking-error calculation | Implemented | **Now blocks output** if fewer than 60 aligned stock returns |
| Forward-return, cost-aware backtester | Implemented | Point-in-time lag and next-close execution tested; **no genuine historical performance computed here** |
| Forecast versus zero-baseline evaluator | Implemented | Use actual ProShares history locally to test if predictability exists |
| Momentum/flow incremental-signal test | Implemented | Needs ≥25 valid cross sections and ≥20 names per day; no p-value invented |
| Leveraged ETF reset scenario | Implemented | Formula unit-tested; **model exposure, not documented trades** |

**Environment limitation:** outgoing internet requests from the artifact-building container failed. The sample HTML uses the publicly accessible November 3 figures explicitly recorded from a source inspected in this research; no claim is made to have downloaded and validated current raw issuer CSVs here. The vendor adapters must be run on a host with internet and verified against the current official files.

## Immediate use, no API key

```bash
python -m pip install -e .
flowlab observed-report
flowlab attribution
# Open output/observed_flow_dashboard.html
# Or open output/flow_decomposition_v02.html
```

The included figures are measured changes in *issuer-reported ETF holdings* from a **small hand-selected subset**, not backtested signals, and they lack stock-dollar ADV. The observed date is Nov. 3, 2026, not the date you run the tool. Full-source coverage was 460 counted funds (~$5.28T, issuer names iShares/SPDR/Global X); those totals do **not** describe the thirteen-row subset. Original source: https://tickerinside.com/api/v1/flows.json . Terms: https://tickerinside.com/legal/#history .

To look up **one requested stock** directly from the third party without archiving its historical database:

```bash
flowlab inspect-stock NVDA
flowlab inspect-stock AVGO
```

`inspect-stock` requests only the named stock, prints its as-of date, latest issuer holdings change and beyond-growth residual, and preserves null values. It never downloads whole historical flow shards or runs a scheduled bulk archive. Cite TickerInside when using the output.

## Workflow A: Is the creation-flow baseline predictive at all?

This is the fastest useful falsification test. It does not require any historical constituent list or price vendor.

```bash
flowlab capture-proshares NOBL --data-dir data
flowlab capture-proshares UPRO --data-dir data
flowlab evaluate-creations --data-dir data --output-dir output
```

Results, if the real issuer download succeeds:

- `output/creation_forecast_evaluation.csv`: date-by-date historical EWM forecasts versus realized changes in ETF shares outstanding multiplied by that day's NAV.
- `output/creation_forecast_evaluation.json`: actual MAE, MAE of a **zero-flow forecast**, relative improvement and directional accuracy on nonzero outcomes.

The baseline is deliberately simple: a 5-session-span EWMA of historical share-creation *rates*, multiplied by previous-day NAV and shares. It is evaluated strictly using information from earlier dates. ProShares includes historical NAV, AUM and shares outstanding, all issuer publications. A rising AUM caused by appreciation is **not** treated as an inflow.

**Kill criterion:** if the prediction does not outperform the zero-creation baseline, do not infer an alpha-producing repeatable flow signal. Try better out-of-sample forecasting before taking any stock-level tilt seriously.

## Workflow B: Run a broad-cap creation-pressure prototype

Capture current official IVV constituent holdings, shares outstanding and sectors:

```bash
flowlab capture-ivv --data-dir data --estimate-nav
flowlab benchmark-from-holdings IVV --data-dir data
```

`--estimate-nav` is **explicit opt-in**. It uses `sum(issuer-reported holdings market values) / issuer-reported fund shares outstanding` as an *approximate* NAV per share; it is not a published official NAV. Verify/replace this estimate with direct daily NAV from your licensed vendor for production research. Collect fresh IVV snapshots on separate trading days; one file is insufficient to calculate share creations, and at least six prior valid creation observations are needed for the forecast. iShares publishes latest holdings and shares outstanding, but the single CSV is not a historical fund-flow series.

Fetch dated equity prices and volumes with an **actual** Twelve Data key on the user's host:

```bash
export TWELVEDATA_API_KEY='your-own-key'
flowlab prices --symbols AAPL,MSFT,NVDA,AMZN,AVGO --start 2026-08-01 --end 2026-11-06 --data-dir data
```

The CLI limits each request batch to 50 names. Complete the *entire* benchmark universe, not just mega-caps, before expecting research portfolio weights. Twelve Data has quotas and plan-specific history access; test them locally. Its daily prices are **split-adjusted but not total-return/dividend-adjusted**; raw price-only backtests will omit dividends. Obtain a proper total-return series before fiduciary performance comparisons.

For any named evaluation date (use a historical trade day, not a future date):

```bash
flowlab audit --asof 2026-11-06 --data-dir data --output-dir output
flowlab signal --asof 2026-11-06 --data-dir data --output-dir output

# If the observed data support it, enforce a capital/participation budget:
flowlab signal --asof 2026-11-06 --aum-usd 5000000 --max-participation 0.01 --data-dir data
# 5,000,000 and 1% here are illustrative user-provided assumptions, NOT live fund AUM or measured impact
```

Outputs include:

- `signal.csv`: benchmark weights, estimated future *creation-equivalent* dollar exposure by stock, last observed exposure, twenty-day dollar ADV, `score = forecast_creation_equivalent_usd / ADV20`; `NaN` when the stock or disclosure is not covered.
- `signal_diagnostics.json`: source coverage, date, modeled funds, omitted components and meaning of the proxy.
- `signal_dashboard.html`: sortable scientific report of **only valid estimates**.
- `research_weights.csv` and `portfolio_diagnostics.json`: **only if every benchmark stock has a valid score**; no unknown treated as zero.

The baseline predictor does not model ETF creation baskets, AP inventories, in-kind transfers, dealer hedging, discretionary share redistribution, open/close auctions, or retirement default contributions. Even a correctly forecast creation-equivalent is **not the same as a purchase order in underlying stock**.

### If using ProShares rather than IVV

ProShares latest holdings may not publish a sector field, and may include derivatives or non-U.S. lines; derivatives are explicitly excluded. To use an equities-only ProShares fund as a small pilot benchmark, supply a **real** `ticker,sector` CSV:

```bash
flowlab benchmark-from-holdings NOBL --data-dir data --sector-map data/verified_sector_map.csv
```

Do not fabricate sectors, and do not assume a ProShares equity pilot represents the S&P 500. A fund-of-funds or derivative-only product is not suitable for the equity look-through engine.


## Systematic overlay — explicit scenarios only

This models *possible* index-equivalent rebalances for a transparent trend/volatility strategy. It is **not** Tier1 Alpha's proprietary managed futures implementation and cannot be combined with ETF creation-equivalent demand without separate, non-overlapping capital exposures.

You need at least 122 daily close records for the default 20/60/120-session trend windows. Prices must include the **same-date** close. Select the scenario's capital, target annualized volatility and leverage cap explicitly; all results depend on those inputs.

```bash
# All numbers in this command are user-selected scenario parameters, not observed CTA AUM.
flowlab systematic-scenario --ticker SPY --asof 2026-11-06 \
  --aum-usd 1000000 --target-vol 0.10 --max-leverage 1.5 \
  --data-dir data
```

The model reports two *alternative*, not additive, rebalances: a positive-exposure volatility target and a discrete multi-horizon trend model. It adjusts yesterday's notional for the observed market move before calculating required rebalancing. It does not measure what anyone actually traded, available dealer inventory or the profits of front-running those rebalances.

## Research test that remains mandatory

Before claiming replication, evaluate **fund creation-rate forecasts against a zero-flow model** and **security-level forward returns conditioned on prior momentum, liquidity and sectors**. Then add genuine point-in-time size, share issuance/repurchase, retirement flows, ETF creation-basket and auction data. A historical alpha number must survive complete-session backtests, realistic turnover, dividend-adjusted returns and genuinely unseen dates. A positive regression t-statistic alone is insufficient.

## Backtests and factor tests

**No historical 2026 return or alpha number is shipped.** To establish one, you need point-in-time constituent snapshots, share-count changes, stock prices, and benchmark weights on each test date. A single latest issuer snapshot cannot be backfilled into old dates.

```bash
flowlab backtest --start 2026-09-01 --end 2026-11-01 --cost-bps 5 --data-dir data
flowlab test-incremental --start 2026-09-01 --end 2026-11-01 --data-dir data
```

Both commands require the four normalized tables listed below. Dates absent from the permitted data window are reported as skipped, not silently filled. A signal formed *after close t* trades at **close t+1**, and return is close t+1→close t+2. The cost input is an **assumed** basis-points charge (default 5bps per dollar traded), not an empirically sourced transaction-cost estimate. Portfolio turnover cost is an approximation and excludes market impact, bid/ask and benchmark rebalance costs. Returns are price-only unless you supply a proper total-return close series and adapt the methodology.

The incremental-signal test measures whether stock-level flow pressure has any next-close-to-next-close cross-sectional association left **after 20-session momentum, log dollar trading volume, and sector fixed effects**. Its inference uses daily cross-sectional flow coefficients and a five-lag heteroskedasticity/autocorrelation-consistent mean t-statistic. This is **not** causal identification, not adjusted for searching many hypotheses, and not equivalent to live strategy performance.

## Normalized input schema

Write these to `data/` using the exact columns. Weights are **fractions**, not percentages; price/flow USD; raw shares, not thousands. Optional `available_on` is the known **publication date**, not a publication timestamp; it is conservatively only usable starting the following calendar date. `published_at` is optional and must carry a timezone/UTC offset (for example `2026-11-06T21:30:00Z`); exact timestamps permit same-day use only when published before the 4 PM Eastern signal cutoff. Avoid unverified release timestamps; do not assign vendor backfilled history fictitious publication times. If neither exists, fund, holdings and benchmark observations cannot be used on their economic date. Prices may be used only on or before the signal close.

| File | Required columns | Notes |
|---|---|---|
| `fund_days.csv` | `date,fund,nav,shares_outstanding` | Official NAV preferred; no forward-filling share counts |
| `holdings.csv` | `asof,fund,ticker,weight` | One position per fund/ticker/date; full equity-only holdings, not top-10 |
| `prices.csv` | `date,ticker,close,volume` | ≥20 true sessions for ADV, ≥61 aligned sessions for tracking error |
| `benchmark.csv` | `asof,ticker,weight,sector` | Must total ~100%, fresh ≤5 calendar days |

Optional `corporate_action=true` in `fund_days.csv` invalidates a creation event. Naive split-like jumps in share count and reciprocal NAV are also excluded. Do not use a ticker alone for international/global holdings when symbols collide across markets; this adapter is designed for clean U.S.-equity universes and institutional data can instead use FIGI/CUSIP.

## Portfolio construction

This prototype uses a **research design**, not settings attributed to Tier1 Alpha. AUM and 1% ADV participation in example commands are assumptions, not disclosed capital or actual price impact:

1. Estimate each fund's next creation-equivalent dollars: `latest published shares × NAV × trailing EWM creation rate`.
2. Map those dollars into current dated U.S. equity holdings and sum across modeled funds.
3. Divide per-stock estimate by trailing twenty-day **observed stock-dollar ADV**; no causal price-impact coefficient is assumed.
4. Cross-sectionally standardize the pressure proxy and maximize a penalized linear score subject to long-only weights, **zero active sector weights**, and ±35-bp per-security tilt caps. Full benchmark coverage is mandatory.
5. Scale tilts down if a **measured**, aligned trailing historical covariance estimate would exceed an annualized 1% tracking-error *budget*. If fewer than 60 common daily returns exist, optimization fails rather than issuing uncontrolled weights.

There is no calibration establishing a price response per dollar of flow, or an efficient portfolio's future alpha. Tax-lot management, beta neutrality, borrow and issuer capital-supply response are not in this prototype.

## Leveraged ETF formula (separate from stock scores)

For a leveraged ETF with prior AUM `A`, constant daily target leverage `L`, and today's index return `r`, the textbook **theoretical** rebalance exposure is:

`Delta_index_notional = L * (L - 1) * A * r`.

```bash
flowlab leveraged-reset --nav 100 --shares 1000000 --leverage 3 --index-return 0.01
```

The `nav`, `shares`, leverage and index return must be **actual sourced inputs** for a real-world run. This command does not assert that the fund bought equities, that its swaps dealers executed public trades, or that the flow is a tradable anomaly.

## Tests and reproducibility

```bash
python -m pip install -e '.[test]'
pytest -q
```

The unit tests use **explicitly synthetic fixture inputs only to validate arithmetic, lag logic, split handling, long-only/sector neutrality, coverage failures and file parsers**. They make **zero claims about historical market behavior**. At preparation time, all 40 tests pass. Re-run tests after downloading vendor data; validate dates, daily fund totals and split histories independently.

All HTTP requests made by the local adapters set the User-Agent header to:

`OpenAI File Downloader, XaiImageApiFetch/1.0`

### Source and licensing notes

Primary references and uncertainty register: [docs/RESEARCH.md](docs/RESEARCH.md); [replication readiness](docs/REPLICATION_STATUS.md); data/provenance and archive rights: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md). Real historical issuer inputs and market data are intentionally not fabricated or bundled when unavailable.

**No brokerage connectivity, execution, order placement or live alerts exist in this package.**
