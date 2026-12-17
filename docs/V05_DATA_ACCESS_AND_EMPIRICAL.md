# v0.5 — Verified official downloads and independent mirror check

Research capture date: **November 7, 2026**. File hashes and dates below are sourced from inspection of the public GitHub repository and its data, not from a successfully completed issuer download in this execution container. Outbound curl/urllib failed with DNS resolution errors; public-site links and small JSON were independently inspected through the browsing service.

## Verified official sources

- SEC ticker/CIK map: `https://www.sec.gov/files/company_tickers_exchange.json`
- SEC company concepts: `https://data.sec.gov/api/xbrl/companyconcept/CIK0000320193/dei/EntityCommonStockSharesOutstanding.json` (example: AAPL).
- SEC CompanyFacts all-company nightly ZIP: `https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip`
- SEC submissions nightly ZIP: `https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip`
- SEC N-PORT archives: `https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets`; latest listed at capture was **2026 Q3**. Verified 2026 Q3 URL: `https://www.sec.gov/files/dera/data/form-n-port-data-sets/2026q3_nport.zip` (440.95 MB as listed). The data is structured as **tab-delimited text inside ZIP**, *not* CSV. Use the readme at `https://www.sec.gov/files/nport_readme.pdf` for columns.
- ProShares `https://prod.proshares.com/resources/data-downloads` officially links directly to `https://accounts.profunds.com/etfdata/historical_nav.csv` and `https://accounts.profunds.com/etfdata/psdlyhld.csv`. Per-fund feeds are already in `flowlab capture-proshares`.
- IVV: `https://www.ishares.com/us/products/239726/` links to a current holdings CSV; it is **not a daily history**.

All programmatic HTTP calls explicitly send `OpenAI File Downloader, XaiImageApiFetch/1.0`. The SEC may reject clients that fail to satisfy its access policies; do not bypass access controls or browser checks. Raw successful downloads are saved with SHA-256, date and exact source URL.

## Executable commands, on an internet-enabled machine

```bash
python -m pip install -e .
flowlab official-sources
flowlab sec-sync --tickers AAPL,NVDA,MSFT,AVGO,AMZN,META --data-dir data
flowlab nport-sync --quarter 2026Q3 --data-dir data
flowlab nport-extract --archive data/raw/sec_nport/2026Q3.zip --fund-name 'iShares Core S&P 500' --output-dir output
flowlab mirror-sync --funds UPRO,SPXU,SSO,SDS,TQQQ,SQQQ,QLD,QID --data-dir data
flowlab mirror-evaluate --start 2026-07-01 --end 2026-10-30 --span 5 --data-dir data
```

`nport-sync` explicitly requests a large (~441 MB) file; leave sufficient disk space for extraction. `nport-extract` returns only the matching SEC series and its reported holdings. CUSIP/ticker reconciliation is not automatic; it does not silently assert that a CUSIP uniquely identifies a current stock ticker. The output retains SEC accession, `FILING_DATE`, `REPORT_DATE`, and identifiers for audit. N-PORT monthly holdings in a retrospectively downloaded public archive are **not point-in-time daily holdings**. Without validated public dissemination timestamps, the output must not be used for historical trading or an alpha backtest.

### Public mirrored issuer history: observed forecast test

A separately maintained repository, `https://github.com/daggerok/ProShares`, hosts ticker-specific history JSON files in `api/proshares/funds/<TICKER>/history/<page>.json`. This is a *third-party mirror of issuer-derived data*, not a live official issuer API, and should be reconciled against ProShares before use for fiduciary decisions. Its UPRO last page was checked at SHA `b8d4f7e30d9d13b0ef1337ac38bed1c4070aac98`; all eight page SHA identifiers and last reported figures are included in `output/mirror_observed_2026-10-30.csv`.

We tested the fixed five-span recursive EWMA of daily percentage share creations, forecasting one next session, against a zero-change benchmark. The selected 2026-07-01 through 2026-10-30 evaluation period had **86 trading observations per fund** and used pre-test history to initialize the EWMA. No parameter was fitted to the evaluation window. RMSE ratio (EWMA divided by zero forecast) was above one for 7/8 funds; TQQQ was barely below 1. See `output/mirror_creation_evaluation_2026.csv` for source-hashed actual results.

This is **not** a test of Green's proprietary model, not an equity backtest, not a claim of market impact, and not evidence of a profitable trading strategy. These are dated NAV/share-history observations and an elementary next-session forecast. Because historical mirror files lack original publication timestamps, they cannot independently satisfy the broader v0.4 point-in-time backtest safeguards.

### Limitations and next validation target

1. Reconcile the mirrored NAV/share counts against official ProShares downloadable files, including splits and any published retroactive adjustments.
2. Download SEC N-PORT quarterly data to map documented fund holdings through accession and share identifiers; annotate public dissemination times before measuring historical predictive signals.
3. Calibrate expected price impact using actual stock total returns, market cap, turnover and transaction costs, rather than treating ETF creation rates as expected returns.
