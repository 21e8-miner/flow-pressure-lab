# Tier1 Alpha — filing-constrained reconstruction, as of November 20, 2026

## What the November 20 filing actually establishes

The SEC filing is a preliminary registration statement for two funds in **The Advisors' Inner Circle Fund II**, trust CIK `0000890540`. It does not establish that either ETF has begun trading. The benchmark and fee schedules remain placeholders. The document requests effectiveness 75 days after filing, subject to amendments.

Source: https://www.sec.gov/Archives/edgar/data/890540/000139834426020391/fp0101806-1_485apos.htm

**BOGL**: passive-aware U.S. large-cap stocks, a 1–1.5% targeted annualized tracking-error range versus an unnamed capitalization-weighted ~500-company U.S. benchmark. The disclosed selection inputs include estimated flows from ETFs and other rule-based investors, stock demand in relation to volume and volatility, and changes in relative passive ownership. Vident executes trades. Neither proprietary signal weights nor an audited alpha record are in the filing.

**BGLH**: an equity allocation that generally ranges from 25–70% of net assets, and managed futures generally ranging from 30–75% of net assets **measured on a notional basis**. The exposures do not represent a single 100% asset allocation. Tier1's macro model adjusts equity exposure based on the potential imbalance of systematic buying/selling. It may use equity index futures, including shorts, to alter effective market exposure. The Altis-managed sleeve trades commodity, fixed-income, and short-interest-rate futures using trend and other signals; currencies may be used for margin settlement/hedging. Vident trades the equity sleeve. No execution rules for the allocation model are disclosed.

The filing says entire holdings will be disseminated daily **when the funds are operating**. The daily portfolio website, principal exchange, fees, benchmark, and available performance history are not complete at filing time. In-kind creation/redemption baskets are not necessarily identical to portfolio holdings.

## October 30 evidence from real, but mirrored, ETF data

Source rows: `data/proshares_mirror_oct29_oct30_2026.csv`. These are issuer-derived ProShares data copied from the public `daggerok/ProShares` Git mirror, with the file-content SHA for each fund recorded in the CSV. This data is a third-party copy, not a direct source-host download. Raw mirror collection via the linked GitHub reader was performed November 20; old dates are **backfilled vendor records**, not historical publisher timestamps.

Index price-close inputs: `data/index_close_oct29_oct30_2026.csv` (third-party published close values, not fund-implied proxies). The calculation used 4 leveraged/inverse products on S&P 500 (UPRO, SPXU, SSO, SDS) and 4 on Nasdaq-100 (TQQQ, SQQQ, QLD, QID). This is an incomplete sample of all leveraged funds and other positioning vehicles.

At prior-day fund net assets `A`, index return `r`, and leverage `L`, the theoretical frictionless daily reset exposure is:

`Q_reset = L*(L-1)*A*r`.

The share-change-linked exposure proxy is:

`Q_creation = L*(shares_t - shares_previous) * NAV_t`.

Neither is a cash-equity order or observed transaction. Both assume leverage goes to the underlying, while funds actually use futures and swaps, hold collateral, transact intraday, and can offset flows against existing exposure. Same-day closing market return is **not** available to the investor before that close; the experiment is retrospective.

Results, close-to-close on October 30:

| Underlying | Index price change | Prior net assets of 4 funds | Theoretical reset exposure | Creation-linked exposure proxy |
|---|---:|---:|---:|---:|
| S&P 500 | -1.8175% | $15.034B | -$1.046B | -$0.044B |
| Nasdaq-100 | -3.4611% | $52.183B | -$9.248B | +$2.960B |

Do **not** sum these as independent security-level stock sales. Index membership overlaps, and dealers may offset exposures without executing underlying equity baskets. Do not treat this as a measured flow model or as proof of a market return forecast.

### Backfilled 86-session falsification check

`data/mirror_2026_proxy_86days.csv` records 86 sessions, July 1–October 30, from four mirrored leveraged-fund histories per index. The daily underlying return is estimated as the **median of four levered NAV returns divided by each fund's signed leverage**. The end-of-day proxy (`theoretical reset + creations`) is compared to the next session's similarly fund-implied index return.

| Index | Next-day pairs | Correlation | Naive independent-session p-value | High-minus-low 8-day tail mean next-day return |
|---|---:|---:|---:|---:|
| S&P 500 proxy | 85 | -0.027 | 0.805 | -0.09 percentage points |
| Nasdaq-100 proxy | 85 | +0.082 | 0.453 | +0.43 percentage points |

The p-values are not robust to market regimes, dependence, overlapping economic exposure, errors in leverage-adjusted returns, or strategy search. The tails have only 8 observations each. This does not establish a profitable signal and is not a valid test of Green's proprietary market-wide allocation model. It measures the inadequacy of a much simpler proxy.

The independent October 30 closing-index-return experiment uses actual third-party index price closes, whereas the 86-day panel uses the **levered-fund-inferred index-return proxy**; consequently they yield slightly different theoretical reset totals.

### A real survivorship and revision problem

On November 19, ProShares implemented a QID 1-for-4 reverse split. The older archive snapshot showed October 30 NAV 15.0906, shares 20,298,900, and AUM $306.323M; a later mirror snapshot showed October 30 NAV 60.3624, shares 5,074,730, and the same AUM. Those are different share-count bases for the **same historical date**, a mostly exact 4x/0.25x transform. Mirror content hashes also changed. If a historical panel mixes archived and freshly revised data, it may produce spurious creations. Version snapshots must be pinned and split bases reconciled.

Issuer announcement: https://www.proshares.com/press-releases/proshares-announces-share-splits

## Source-confirmed Altis research path

The November 20 Tier1 prospectus describes Altis using trend-following and non-trend signals across commodities and rates. The October 2026 preliminary Harbor Managed Futures ETF filing independently names Altis as sub-adviser for a futures-only product with broadly similar disclosed markets and signals:

https://www.sec.gov/Archives/edgar/data/1860434/000119312526422810/d206359d485apos.htm

Altis Enhanced Macro's third-party program profile identifies trend, yield, and **cross-asset valuation** as its three alpha categories. These are publicly described categories, not a public replicable parameterization. Its profile is unaudited by this project:

https://www.autumngold.com/Advisor/cta_profile.php?id=115505

The older Simplify CTA ETF is a *historical* comparator for Altis, but has serious attribution breaks. Its **official annual shareholder report** says the fund began emphasizing trend-following more heavily in **March 2026**, reducing other indicators, and returned **1.62%** for the fiscal year ending June 30, 2026, versus **18.23%** for the SG CTA Index. Altis advised on futures, but Simplify retained implementation authority, so this fund's return is not the standalone Altis model return. Simplify's filing indicates Altis then departed effective **August 31, 2026**. Do **not** attribute subsequent CTA returns or current CTA positions to Altis. When the proposed Harbor ETF and BOGL/BGLH launch, compare **actual** dated contract exposures and stock holdings; do not assume the sleeves are identical or that one fund's return is another's sleeve return.

Official Simplify CTA shareholder report (HTML): https://www.sec.gov/Archives/edgar/data/1810747/000182912626009902/R2.htm

Effective August 31 Altis departure notice: https://www.sec.gov/Archives/edgar/data/1810747/000182912626009547/simplifyexcha_497.htm

## Next measurable constraints

1. **BOGL:** obtain the exact benchmark and daily total actual holdings, compare active weights by security against independent mechanical-demand and lagged published ownership measures. Cross-validate against liquidity, size, turnover, and momentum factors.
2. **Passive ownership:** reconcile registered fund and underlying-stock share identifiers and calculate observed direct ownership using **publication timestamps**. Report a partial-coverage fraction unless ownership universe and denominator are independently complete. Compare changes only with a stable fund universe.
3. **BGLH:** measure effective equity delta using lagged cash stock weights plus long/short index-futures exposures; keep gross managed-futures notional, collateral, and estimated futures P&L separate.
4. **Altis:** attribute future P&L at the contract level using quantities, multipliers, settlement changes, FX, and collateral carry. Report daily futures turnover separately from the SEC portfolio-turnover statistic (which usually excludes short-dated futures).
5. **Live falsification:** maintain independent out-of-sample signal baselines and quantify after-cost information ratio on held-out periods. There is currently no verified Tier1 alpha series or live replication.

## What is included

- `flowlab.tier1_report` — generates an HTML evidence board and three CSV/JSON empirical outputs using the archived, dated inputs.
- `flowlab.levered_panel` — NAV/share/AUM validation, theoretical daily reset exposure, creation-linked index exposure, split-basis revision diagnostics.
- `flowlab.passive_ownership` — partial-coverage, publication-aware ownership fraction and stable-coverage change gates.
- `flowlab.tier1_filing` — disclosed fund constraints and exposure-denominator distinctions.
- `flowlab.tier1_watch` — optional online scan for newer Tier1 filings inside its **multi-series** SEC trust; checks candidate document bodies, not just the trust CIK. Uses the specified HTTP User-Agent via `official_data.download_raw`. It is not a background watcher.

Run from the extracted project directory: `python -m flowlab.cli tier1-filing-report --output-dir output`. An online watch is `python -m flowlab.tier1_watch --output-dir data/tier1_edgar --max-candidates 20`. This session cannot resolve arbitrary external DNS through Python, so the watcher itself was unit tested only, not live-executed here.
