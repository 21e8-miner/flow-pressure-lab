"""Filing-aware empirical diagnostics from dated public observations."""

import argparse
import csv
import html
from collections import defaultdict
from pathlib import Path

from flowlab.lagged_proxy import summarize_proxy
from flowlab.levered_panel import grouped_components, index_close_return, read_observations, historical_revision
from flowlab.tier1_filing import FILING_URL


def run(input_directory: Path, output_directory: Path) -> dict:
    proxy_test = summarize_proxy(input_directory / "mirror_2026_proxy_86days.csv", output_directory)
    observations = read_observations(input_directory / "proshares_mirror_oct29_oct30_2026.csv")
    closes = defaultdict(dict)
    with (input_directory / "index_close_oct29_oct30_2026.csv").open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            closes[row["family"]][row["date"]] = float(row["close"])
    returns = {
        family: index_close_return(day["2026-10-29"], day["2026-10-30"])
        for family, day in closes.items()
    }
    components = grouped_components(observations, returns)
    grouped = defaultdict(lambda: defaultdict(float))
    for row in components:
        for field in ("theoretical_reset_index_exposure", "creation_linked_index_exposure_proxy", "prior_aum"):
            grouped[row["family"]][field] += row[field]
    output_directory.mkdir(parents=True, exist_ok=True)
    with (output_directory / "v06_levered_oct30_components.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(components[0]))
        writer.writeheader()
        writer.writerows(components)
    with (output_directory / "v06_levered_oct30_groups.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["family", "index_return", "prior_aum", "theoretical_reset_index_exposure", "creation_linked_index_exposure_proxy"])
        writer.writeheader()
        for family, vals in sorted(grouped.items()):
            writer.writerow({"family": family, "index_return": returns[family], **vals})

    qid_history = historical_revision(
        old_nav=15.0906, old_shares=20298900,
        new_nav=60.3624, new_shares=5074730,
    )
    proxy_rows = "".join(
        "<tr><td>{}</td><td>{}</td><td>{:+.3f}</td><td>{:.3f}</td><td>{:+.3%}</td></tr>".format(
            family, vals["lagged_pairs"], vals["lagged_correlation"],
            vals["naive_pvalue_independent_sessions"], vals["high_minus_low_tail_difference"]
        ) for family, vals in proxy_test["families"].items()
    )
    rows = "".join(
        "<tr><td>{}</td><td>{}</td><td>{:+.2%}</td><td>{}</td><td>{}</td></tr>".format(
            html.escape(row["ticker"]),
            html.escape(row["family"]),
            row["share_change"] / next(d.shares for d in observations if d.ticker == row["ticker"] and d.date == "2026-10-29"),
            f'${row["theoretical_reset_index_exposure"] / 1e9:+,.2f}B',
            f'${row["creation_linked_index_exposure_proxy"] / 1e9:+,.2f}B',
        ) for row in components
    )
    group_rows = "".join(
        "<tr><td>{}</td><td>{:.2%}</td><td>${:,.2f}B</td><td>${:+,.2f}B</td><td>${:+,.2f}B</td></tr>".format(
            family, returns[family], vals["prior_aum"] / 1e9,
            vals["theoretical_reset_index_exposure"] / 1e9,
            vals["creation_linked_index_exposure_proxy"] / 1e9,
        ) for family, vals in sorted(grouped.items())
    )
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Tier1 forensic — 20 November 2026</title>
<style>body{{font-family:system-ui,-apple-system,sans-serif;max-width:1120px;margin:auto;background:#09121e;color:#f1f5fb;padding:32px 24px;line-height:1.55}}a{{color:#6ed7ff}}h1{{font-size:2.4rem;line-height:1.1}}.sub{{color:#9cb0c4}}.card{{background:#111e2d;border:1px solid #29394a;border-radius:12px;margin:18px 0;padding:22px;overflow-x:auto}}.pill{{display:inline-block;padding:4px 10px;border-radius:15px;background:#1b4660;color:#d5f4ff;margin:2px}}table{{border-collapse:collapse;width:100%;min-width:660px}}th,td{{text-align:right;padding:11px;border-bottom:1px solid #2c3d50}}td:first-child,th:first-child{{text-align:left}}th{{color:#b9d2e3;font-size:.86rem}}.accent{{color:#6ed7ff}}.alert{{border-left:4px solid #ffc66b;padding:12px 20px;background:#28251d}}strong{{color:white}}small{{color:#b9c9d8}}</style>
<body><p class="sub">FLOW PRESSURE LAB / NOVEMBER 20, 2026</p><h1>Tier1 strategy: <span class="accent">filing facts + observed flow diagnostics</span></h1>
<p>SEC filing evidence for BOGL and BGLH, with an independent October 30 case study using issuer-derived ProShares mirror observations. <strong>No live fund weights, issuer order-flow executions, stock-selection alpha, or market-timing skill are inferred.</strong></p>
<div class="card"><span class="pill">BOGL</span><h2>Benchmark-relative flow selection</h2><p>Expected stock demand / trading volume / volatility / change in relative passive ownership. Benchmark-sector and beta discipline; targeted tracking error 1–1.5%. Official benchmark not yet specified.</p><span class="pill">BGLH</span><h2>Regime allocation + managed futures</h2><p>Typical equities 25–70% of assets and managed futures 30–75% notional; equity index futures may separately add or subtract equity exposure. Altis manages futures; Vident executes equity trades. Percentages use different denominators and are not a 100% asset-allocation pie.</p><p><a href="{html.escape(FILING_URL)}">SEC prospectus (filed November 20)</a></p></div>
<div class="card"><h2>Observed market on October 30, 2026</h2><p>Closing index changes. Theoretical daily leveraged-product reset demand uses <code>L(L−1) × prior AUM × index return</code>. Creation-linked proxy uses <code>L × share change × current NAV</code>. Both are index-equivalent exposure estimates, not observed trading or intraday forecasts.</p>
<table><thead><tr><th>Underlying</th><th>Index change</th><th>Previous-day net assets covered</th><th>Theoretical reset</th><th>Creation-linked proxy</th></tr></thead><tbody>{group_rows}</tbody></table></div>
<div class="card"><h2>Underlying funds</h2><table><thead><tr><th>Fund</th><th>Underlying</th><th>Shares change</th><th>Theoretical reset</th><th>Creation-linked proxy</th></tr></thead><tbody>{rows}</tbody></table></div>
<div class="card"><h2>Retrospective 86-session falsification test</h2><p>July 1–October 30, 2026. Historical ProShares mirror snapshots for 4 funds per index. Predictor: inferred end-of-day reset plus ETF share-change exposure; outcome: next session implied index return. The sample is small, mutually overlapping, and not point-in-time. Reported p-values assume independent sessions and are <strong>not</strong> trade-system validation.</p><table><thead><tr><th>Underlying</th><th>Lagged pairs</th><th>Correlation</th><th>Naive p-value</th><th>Top/bottom 8-day next-return spread</th></tr></thead><tbody>{proxy_rows}</tbody></table><p><strong>Interpretation:</strong> this dataset does not establish a tradable advantage or justify estimating BGLH allocation performance.</p></div>
<div class="card"><h2>Point-in-time data warning</h2><p>QID's October 30 NAV and shares were retroactively changed after a <strong>1-for-4 reverse split effective November 19</strong>. An earlier mirror snapshot showed NAV 15.0906 and 20,298,900 shares; the latest snapshot showed NAV 60.3624 and 5,074,730 shares. The product is the same net assets. Changes in vendor data snapshots must be archived, not overwritten.</p><p>Detected NAV multiplier: <strong>{qid_history['nav_multiplier']:.2f}×</strong>; shares multiplier: <strong>{qid_history['shares_multiplier']:.2f}×</strong>; shares-basis changed: <strong>{qid_history['share_basis_changed']}</strong>.</p></div>
<div class="alert"><strong>Interpretation limit:</strong> The reset model presumes frictionless daily leverage maintenance; real funds may trade futures and swaps, use earlier hedges, hold cash, or net creations against resets. The closing market return was not available before the close. This cannot be backfilled into a same-day pre-close strategy.</div>
<p><small>Data: ProShares issuer-derived mirrored JSON in daggerok/ProShares, Git object SHAs in the packaged CSV; SPX closing prices from portfolio-terminal; NDX closing prices from Yahoo/FinanceInTime. Sample: 8 selected leveraged and inverse funds only. Report calculated from dated observations.</small></p></body></html>"""
    (output_directory / "v06_tier1_filing_flow.html").write_text(page, encoding="utf-8")
    return {"index_returns": returns, "grouped": {k: dict(v) for k, v in grouped.items()}, "qid_revision": qid_history}


def main():
    parser = argparse.ArgumentParser()
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--data-dir", type=Path, default=root / "data")
    parser.add_argument("--output-dir", type=Path, default=root / "output")
    args = parser.parse_args()
    report = run(args.data_dir, args.output_dir)
    for family, vals in sorted(report["grouped"].items()):
        print(f"{family}: return={report['index_returns'][family]:+.3%}, reset=${vals['theoretical_reset_index_exposure']/1e9:+.3f}B, creation=${vals['creation_linked_index_exposure_proxy']/1e9:+.3f}B")
    print("QID prior NAV/share basis was revised:", report["qid_revision"]["share_basis_changed"])


if __name__ == "__main__":
    main()
