# Tier1 — SUPA500 and cross-ETF rotation evidence

Updated December 17, 2026. Public research replication; no affiliation with Tier1.

## Confirmed evidence

The supplied Julia La Roche interview describes a fund-level liquidity aggregation and security-level delivery model (02:26–04:05); computation reduced from about 45 minutes per security to a claimed tenth of a second (04:12–05:15); approximately 3,500–4,000 ETFs followed for each security (08:20–08:49); sector rotations as a major source of marginal demand (05:27–07:20); and an index with Solactive, called SUPA500 (15:02–15:31). Green describes the mathematics using a fluid-dynamics analogy (09:05–10:02); no proprietary equations are disclosed in the interview.

Green's December 6 post says Solactive began live calculation on December 2, 2026. The official index page identifies **Solactive Tier1 US Large Cap Passive Aware Index NTR**, ISIN **DE000SL0WXW4**, RIC **.SUPA500N**, USD net total return. Solactive explicitly describes modeled passive ownership, expected flow impact, diversification requirements and risk controls.

- Official index: https://www.solactive.com/index/DE000SL0WXW4/
- Green's dated disclosure: https://www.yesigiveafig.com/p/old-dog-new-tricks
- Preliminary BOGL/BGLH filing: https://www.sec.gov/Archives/edgar/data/890540/000139834426020391/fp0101806-1_485apos.htm

The Solactive webpage presently does not expose a parseable public current constituent-weight file or level series in our acquisition environment. We do not fabricate or backfill index levels. The December 2 date is the start of **live** computation, not the historical inception of any backtest shown on the website. There is not yet enough live history to substantiate a durable information ratio.

## Key modification to the research model

A simple ETF flow model treats each fund's net new shares as the demand source. The interview emphasizes transfers *between* fund types. For an investor reallocating an amount `T` from source fund `a` to target fund `b`, the change in economic exposure to security `i` is

`delta_exposure_i = T * (weight_b_i - weight_a_i)`.

Across many observed reallocations, `delta_exposure_i = sum_j transfer_j * (target_weight_ij - source_weight_ij)`.

This is a **stock-level exposure change**, not observed executed demand. Underlying-stock trades may be delayed or intermediated via creation baskets, swaps, futures, or inventories. It is not a return forecast without separate transmission and impact estimation.

The old EWMA of creations should remain a falsification baseline, not the core signal. To approximate Tier1 more closely, the next test must distinguish new capital from *substitution*: broad index → SOXX/DRAM/SOXL, broad index → XLP, broad index → alternative active or passive fund. Add unique event IDs and dated holdings to avoid counting a liquidation and reinvestment as two independent dollars of new aggregate buying. Run controls for size, sector, liquidity, momentum and passive ownership changes.

## December 16 reported weights — scenario, not trading history

Weight sources:

- SPY (official State Street top holdings): https://www.ssga.com/us/en/institutional/etfs/state-street-spdr-sp-500-etf-trust-spy — NVDA 4.95% as of December 16, 2026.
- SPY (Schwab-displayed holdings): https://www.schwab.wallst.com/schwab/Prospect/research/etfs/schwabETF/index.asp?symbol=SPY&type=holdings — WMT 0.88%, MU 1.50% at the observed December 16 holdings display.
- XLP (official State Street): https://www.ssga.com/us/en/individual/etfs/state-street-consumer-staples-select-sector-spdr-etf-xlp — WMT 11.07% as of December 16.
- SOXX (Schwab-displayed holdings): https://www.schwab.wallst.com/schwab/Prospect/research/etfs/schwabETF/index.asp?symbol=SOXX&type=holdings — NVDA 5.84%, MU 8.05% as of December 16.

For two **hypothetical**, separate $50,000 transfers:

| Source → target | Named stock | Source weight | Target weight | Exposure change |
|---|---|---:|---:|---:|
| SPY → XLP | WMT | 0.88% | 11.07% | +$5,095 |
| SPY → SOXX | MU | 1.50% | 8.05% | +$3,275 |
| SPY → SOXX | NVDA | 4.95% | 5.84% | +$445 |

The figures are **exposure arithmetic**, not observed ETF flows or money entering those shares. They use current fund weights, so they must not be used to reconstruct the earlier summer 2026 rotation. Green's interview uses illustrative weights that are materially different from these December 16 observations; this is not evidence that his summer claim about NVIDIA is false.

The Walmart statement in the interview uses approximate WMT weights of 1% in the broad index and 16% in staples. Under those **illustrative** assumptions, a $50,000 rotation generates `$50,000 × (0.16 − 0.01) = $7,500` incremental WMT exposure. Replacing those assumptions with reported December 16 weights gives the $5,095 estimate. Both are arithmetic scenarios.

## How to reproduce

```bash
python -m flowlab.cli supa-index
python -m flowlab.cli rotation-exposure \
  --events examples/rotation_events_hypothetical.csv \
  --weights examples/rotation_weights_2026-12-16.csv \
  --output-dir output
```

`output/rotation_exposure.csv` is machine-readable; `output/v07_rotation_report.html` is self-contained and has an adjustable hypothetical transfer amount.

Once genuine SUPA500 and comparable benchmark daily **net-total-return** levels are available as CSVs with `date,ntr_level`, use:

```bash
python -m flowlab.cli supa-compare \
  --index-levels my_verified_supa_ntr.csv \
  --benchmark-levels my_verified_benchmark_ntr.csv \
  --output-dir output
```

The comparator excludes pre-December 2, 2026 observations and refuses to report annualized tracking error with fewer than 20 paired daily returns. It does **not** infer abnormal returns from its own backtest, its launch-day levels, or a price-only benchmark.

## Research hypotheses and falsification

1. **Rotation differential:** does the cross-ETF net exposure change predict subsequent residual stock returns better than creation-rate EWMA, momentum, size, and ordinary sector membership? The forecast must use fund flows and holdings with a verified availability timestamp.
2. **Two-sided ownership support:** is a stock receiving positive marginal exposure in both broad-index inflows and defensive rotation regimes (as Green proposes for Walmart)? Test a regime-mix weight without using future volatility to define regimes.
3. **Flow × float/liquidity:** does predicted exposure scaled by dollar ADV and volatility add information beyond turnover, free float, and size? Calibrate the execution fraction; do not treat fund transfers as spot purchases.
4. **Tier1 target comparison:** once contemporaneous SUPA500 index weights are published and archived, compare observed active weights to the model's scores. Differences may identify omitted predictors; they are not automatically evidence of alpha.
5. **Live OOS record:** evaluate the published index against a *matched net-total-return* benchmark after the December 2 start, with the true live history separated from back-calculated values and survivorship-revised weights.

Green also claims his index's *backtested* conventional-factor exposures are largely incidental and cites a larger-company tilt. This remains a sponsor claim until independently replicated. The 83% passive-share tipping point discussed later in the interview is conditional on a theoretical model; it is not a dated investable market trigger.
