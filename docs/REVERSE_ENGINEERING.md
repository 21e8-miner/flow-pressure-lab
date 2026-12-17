# Tier1 Alpha: forensic reconstruction of the likely implementation

**Research cutoff:** November 7, 2026. **Scope:** Michael Green / Tier1 Alpha Asset Management and Craig Peterson / Tier1 Alpha Research. **Classification:** publicly confirmed disclosures versus reasoned hypotheses. This is independent research, not Tier1 code, its investor deck, advice, or an independent performance audit.

## Executive finding

Tier1 Alpha Asset Management appears to commercialize a research platform that already sold systematic positioning and dealer-flow modeling to institutional clients. In Bloomberg's August 2026 interview, Green says the earlier Tier1 Alpha Research entity was established while he worked at Simplify, and its work was distributed to hedge funds. Tier1's historical materials describe a full systematic-positioning toolkit, including target-date contributions, options dealer hedging, CTA, volatility control, risk parity, and leveraged ETF forecasts. In his Nov. 6/7 Excess Returns interview, he states that the new team synthetically models these strategies and tracks around 4,000 ETFs and funds, then constructs benchmark-like portfolios with tiny security-level tilts.

The most plausible alpha engine is **forecasted net compulsory demand × price-impact response**, constrained by beta, sector/style exposures, tracking error, execution cost, and stock liquidity. That is a reverse-engineered architecture; exact fund inputs, forecasts, impact calibration, covariance models, holdings, transaction timings and fees are not public.

## Evidence ledger

| Observation | Classification | Sources and limits |
|---|---|---|
| Tier1/Hedgeye commercial research relationship started in July 2023 | Official partnership press release | https://app.hedgeye.com/insights/136818-hedgeye-announces-partnership-with-options-research-provider-tier-1-al?type=macro%2Cmarket-insights |
| Tier1 Research already distributed research to hedge funds before asset manager launch | Green's own statement | Bloomberg Talks August 2026, transcript at https://pod.wave.co/podcast/bloomberg-talks-095336bf-ee7c-4cd7-af7a-ad7fa892a6e8/wall-street-veteran-michael-green-talks-etfs |
| Craig Peterson led the older quantitative research operation | Firm confirmation | https://www.t1acapital.com/about/ and https://tier1alpha.com/about/ |
| Existing Tier1 models covered gamma, vol control, CTA, risk parity, target dates | Public slide deck | https://app.hedgeye.com/mu/6-craig-peterson-tier1-intro and https://accounts.hedgeye.com/products/market_situation_report/973 ; presentation dated 2024, not a November 2026 live strategy file |
| 1-month vs 3-month vol: take higher realized vol in common vol control version | Public slide deck | Tier1 Alpha's presentation slide 11; 21 and 63 trading days here are our session-based approximation, not disclosed exact lookbacks or estimator |
| 4,000 ETFs/funds, synthetic CTA/vol control/risk parity, security-level tilts | Direct interview | Nov 6 Excess Returns transcript: https://excessreturnspod.substack.com/p/full-transcript-mike-green-on-passive-04a |
| Index-like beta 1.0, approx 1% TE and hoped-for 1% alpha | Green's targets | Aug 9 founding note and Nov interview; **not evidence of realized returns** |
| Second planned product combines passive-aware stocks with negative-correlation managed futures | Direct interview | Nov 6 Excess Returns transcript; instruments, trend horizons, hedge costs and actual performance undisclosed |
| Institutional index licensing anticipated | Announced plan, not verified completion | Aug 20 Institutional Investor https://www.institutionalinvestor.com/article/michael-green-cassandra-passive-investing-puts-his-thesis-test ; no verifiable methodology/index live performance found by search cutoff |
| Asset manager registration not complete | Company webpage | https://www.t1acapital.com/ ; Form D for management-company financing is not an ETF prospectus |
| Academic liquidity-weighted square-root impact | Independent academic support | https://bouchaud.substack.com/p/are-financial-markets-unwitting-ponzi and https://www.cfm.com/ponzi-funds/ ; **does not reveal proprietary T1A calibration** |
| Price impact may be partly met by stock-based compensation, not investors selling | Peer-reviewed competing mechanism | Sammon/Shim https://doi.org/10.1093/rfs/hhag032 |
| Structural adverse drift of nonindex active positions | Independent academic support | Unterberg https://www.hannahunterberg.com/research ; correlation is not identification of daily alpha |

## Most plausible model pipeline

### Stage A: who controls the next incremental dollar?

At fund or strategy level, forecast signed future demand. Different flow channels have different clocks:

1. **ETF and mutual fund subscriptions:** fund shares outstanding, creation baskets, NAV, retirement allocation calendar, target-date rebalancing and fund investor persistence. Daily primary creations alone do not identify instantaneous spot stock trades; AP inventory and ETF secondary market may absorb or defer demand.
2. **Systematic allocation:** synthetic CTA normalized momentum and volatility scaling, vol-control exposure target, risk-parity risk contribution, index and leveraged resets. Tier1's older deck gives model conventions, *not* calibrated fund AUM or actual transactions.
3. **Dealer hedge demand:** option inventory response to spot and time decay, plus 0DTE expiration. This is **not directly observed** by standard open interest. The sign of dealer exposures can invert; treat as uncertain.
4. **Retirement/default and model portfolio demand:** durable base flow driven by payroll, demographics, default funds, savings rules and consultant mandates. May be independently estimated from aggregates, but parent target-date fund investments in child index funds must not be double counted against underlying fund creations.

### Stage B: where does that dollar land?

For stock *i*, a transparent approximation of desired exposure is

```
Q_i = SUM_j [ signed_expected_flow_j * portfolio_weight_ji ]
      + systematic_index_equivalent_demand_i
      + expected_benchmark_rebalance_i
```

This expression measures economic demand **equivalents**, not executed spot purchases. The coefficients of transmission to actual equity transactions need calibration by fund type, basket type, dealer inventory, and time-to-execution. In-kind ETF creations are transfers of securities, not necessarily new open-market stock purchases. The measured child fund's primary creations already reflect resulting primary activity; adding target-date look-through to those creations naively counts the same dollar twice.

### Stage C: how large is the expected price response?

A nonlinear impact family consistent with Bouchaud's published discussion is

```
Pressure_proxy_i = daily_stock_volatility_i
                   * sign(Q_transmitted_i)
                   * sqrt(abs(Q_transmitted_i) / average_dollar_volume_i)
```

`Q_transmitted` must be an explicit conditional scenario unless estimated from market observations. This **is not a return forecast** until a price-impact coefficient, functional form, horizon, supply response, and persistence are actually estimated out of sample. It can be compared against simple linear Q/ADV and float-adjusted measures, with a distinct bias/variance tradeoff. Corporate issuance, stock compensation, buybacks, option hedges and depth may materially change the actual net price effect.

### Stage D: convert to an investable benchmark substitute

A likely objective is maximization of expected active return minus risk and transaction-cost penalties, with ∑ delta weights = 0, beta approximately 1, sectors/styles nearly neutral, no negative holdings, limited per-stock tilts, tracking error circa 1%, liquidity capacity and turnover limits. The optimizer may use historical or factor covariance and may dynamically blend flow rankings by source. **Neither that optimizer nor exact constraint parameters are disclosed**, so the code in `flowlab/core.py` is illustrative, not a reverse-engineered reproduction.

### Stage E: diversified, retail-oriented variant

The second proposed product adds a custom-managed futures strategy. One plausible purpose is to offset the same flow-reversal risk amplified by the first product; that purpose is **inferred**, not publicly confirmed. A *negative correlation* profile is a stated design goal, not a guaranteed property of generic CTA trend following. A traditional trend model can be long equities during rising markets and may correlate positively until it has time to reverse. To test the retail fund, one needs documented futures instruments, exposure distribution across equity/rates/FX/commodities, sign rules, collateral and funding, crisis response, and live results net of fees.

## New tests added in v0.3

- `flowlab legacy-volcontrol` mirrors the documented family of rules that takes the **higher** of short/long observed volatility before targeting leverage. AUM/target/cap must be provided. It accounts for return-driven portfolio NAV and exposure drift. The default 21/63 sessions are explicit *analyst approximations* for calendar one-/three-month windows.
- `flowlab impact-scenario` calculates `sigma * signed_sqrt(Q/ADV)` on real observed close/volume inputs **only**, with user-provided transmitted-fraction scenario; missing data stay missing. No impact coefficient or share of actual underlying market orders is invented.
- `flowlab lookthrough` resolves parent/child fund economic exposures without counting each parent and child investment as a new stock trade. Missing constituent data and cyclic fund structures fail rather than being silently ignored.

Tests use **synthetic fixtures exclusively** for software arithmetic and failure behavior. The included thirteen Nov 3, 2026 TickerInside rows are third-party observations and cannot alone validate an impact function.

## Most important non-obvious research hypotheses

1. **Flow transmission by venue, not fund label.** Same exposure can be accommodated in-kind through AP inventory, in futures, in closing auctions, or in cash equity. Predictable ETF AUM is not necessarily predictable lit stock demand.
2. **A beta-1.0 portfolio can profit from relative flow sensitivity without reducing market risk.** Gross flow factor improves a benchmark only if its cross-sectional residual beats cap weighting after controlling for beta, sector, size, momentum, stock issuance and transaction costs.
3. **The supply response can dominate short-horizon demand**. Sammon/Shim find corporate equity supply accommodates index-fund buying over longer intervals. This suggests an interaction with float, insider sales, employee compensation and issuance windows. An annual supply relationship must not be treated as a precisely timed daily sell order.
4. **Market-impact signal versus momentum signal may diverge before a crash.** Green asserts momentum's payoff is related to alignment with a passive-flow factor. To test rather than presume this, freeze a forward definition and measure conditional drawdowns after changes in rank alignment out of sample.
5. **The alpha may be captured in fees/taxes and turnover.** The opportunity may be to rebalance less, or in different execution windows, rather than to maximize a headline daily pressure score. Backtests should compare the optimizer with no-trade bands versus naive daily rankings.
6. **The legacy Tier1 vol/option engine may chiefly inform risk gates rather than stock selection.** This is plausible because the publicly documented old system operated mostly at index level, while the new product requires individual-security impact models. It would be wrong to assume that existing index-level notional estimates are already high-quality stock-level observations.

## Required evidence to claim actual implementation or alpha

- Published T1A index methodology or authenticated daily constituent files; first ETF's N-1A prospectus/portfolio disclosure; strategy fees and live inception date.
- Dated 4,000-fund coverage map, baskets and fund flow forecasts; data point-in-time revision history.
- Disclosure of expected-return calibration, impact model, forecast horizon, TE/sector/style constraints, realized portfolio turnover, timing and capacity.
- Independent out-of-sample total-return performance; benchmark and broad factor attribution; live execution reconciliations.

As of cutoff, these were not verifiable from public sources reviewed. The 2026-10-27 SEC **Form D** covers financing of Tier1 Alpha Asset Management LLC, not performance or holdings of the proposed funds: https://www.sec.gov/Archives/edgar/data/2161464/000216146426000001/0002161464-26-000001-index.htm

## Additional implementation clue: live pilot is not a verified track record

In Bloomberg's August 2026 interview, Green described testing the approach and running variants live for several months. This adds evidence that prototype portfolios existed, but no audited composite, live index history or independently reconciled net-of-fee returns were available in sources reviewed. Do not treat months of internal paper or small-account experience as the claimed 1% alpha.

## Distinguish horizons explicitly

- **Intraday:** 0DTE/dealer inventory and ETF market-maker activity. Standard open interest is not a signed dealer inventory tape.
- **1–10 sessions:** stock/ETF creation forecast and the price-pressure transmission test. Square-root impact often describes execution response, not persistent multi-year return drift.
- **Monthly/quarterly:** payroll/target-date shifts and announced changes in glidepaths. Exact NAV flows and underlying child fund creations can overlap.
- **Years:** corporate equity issuance, compensation dilution and retirement allocation trends. Do not put these on a daily order-flow ledger as if the daily timestamp is known.

Some research finds long-horizon reversal of fund-return inflation after flows push valuations up (van der Beck/Bouchaud/Villamaina, *Self-Inflated Funds*, revised 2025). This is a direct challenge to treating persistent inflows as a permanently positive expected-return premium: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4834390.
