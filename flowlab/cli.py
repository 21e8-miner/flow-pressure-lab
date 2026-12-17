"""Command line workflow."""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path

import pandas as pd

from .rotation import rotation_exposure
from .rotation_report import write_rotation_report
from .supa import INDEX, compare_live_ntr
from .official_data import official_source_manifest, sync_sec_shares, sync_nport, extract_nport_fund_holdings
from .tier1_report import run as tier1_report
from .mirror import sync_mirror_fund, evaluate_mirror_creation_forecast
from .alpha import walkforward_alpha_test
from .sec_supply import load_or_fetch_companyfacts
from .panel import build_alpha_panel
from .return_optimizer import optimize_expected_alpha
from .v04_report import research_dashboard
from .backtest import walk_forward
from .attribution import decompose_holdings_changes
from .audit import audit_inputs
from .regime import momentum_alignment
from .systematic import systematic_scenario
from .structural import legacy_vol_control, lookthrough_exposure, square_root_pressure
from .core import Config, construct_portfolio, create_signal, load_inputs, read_table
from .evaluate import evaluate_creation_forecast, leveraged_reset_estimate
from .factor_eval import make_forward_panel, test_incremental_flow_premium
from .report import attribution_report, observed_report, signal_report
from .vendors import fetch_twelvedata_prices, import_ishares_ivv, import_proshares, inspect_stock_flow


def store_json(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(prog="flowlab", description="Issuer-based flow research; no broker orders")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("capture-proshares", help="Download official ProShares NAV and latest holdings")
    p.add_argument("fund"); p.add_argument("--data-dir", default="data")
    p = sub.add_parser("capture-ivv", help="Download official iShares IVV snapshot (not historical NAV)")
    p.add_argument("--data-dir", default="data")
    p.add_argument("--estimate-nav", action="store_true", help="Explicitly use holdings market value / shares as a NAV proxy")
    p = sub.add_parser("inspect-stock", help="One user-requested TickerInside stock flow lookup; never archives")
    p.add_argument("ticker")
    p = sub.add_parser("prices", help="Fetch dated genuine Twelve Data daily closes and volumes")
    p.add_argument("--symbols", required=True, help="comma-separated tickers")
    p.add_argument("--start", required=True); p.add_argument("--end", required=True)
    p.add_argument("--data-dir", default="data")
    p = sub.add_parser("benchmark-from-holdings", help="Create benchmark from issuer holdings")
    p.add_argument("fund"); p.add_argument("--data-dir", default="data")
    p.add_argument("--sector-map", help="CSV containing ticker,sector if issuer omits sector")
    p = sub.add_parser("signal", help="Calculate flow scores; portfolio only if all weights covered")
    p.add_argument("--asof", required=True); p.add_argument("--data-dir", default="data")
    p.add_argument("--output-dir", default="output")
    p.add_argument("--aum-usd", type=float, help="Real or explicitly assumed capital (USD) for ADV constraint")
    p.add_argument("--max-participation", type=float, default=.01,
                   help="Assumed maximum fraction of one day's stock-dollar ADV traded, default 0.01")
    p = sub.add_parser("audit", help="Assess point-in-time fund, holdings, benchmark, and ADV coverage")
    p.add_argument("--asof", required=True); p.add_argument("--data-dir", default="data")
    p.add_argument("--output-dir", default="output")
    p = sub.add_parser("backtest", help="Run PIT-delayed daily closes only when history available")
    p.add_argument("--start", required=True); p.add_argument("--end", required=True)
    p.add_argument("--cost-bps", type=float, default=5.0)
    p.add_argument("--data-dir", default="data"); p.add_argument("--output-dir", default="output")
    p = sub.add_parser("evaluate-creations", help="Test forecast against zero-flow baseline on real historical NAVs")
    p.add_argument("--data-dir", default="data"); p.add_argument("--output-dir", default="output")
    p = sub.add_parser("test-incremental", help="Test flow signal conditional on momentum, liquidity and sector")
    p.add_argument("--start", required=True); p.add_argument("--end", required=True)
    p.add_argument("--data-dir", default="data"); p.add_argument("--output-dir", default="output")
    p = sub.add_parser("leveraged-reset", help="Theoretical index-equivalent rebalancing, not stock trades")
    p.add_argument("--nav", type=float, required=True); p.add_argument("--shares", type=float, required=True)
    p.add_argument("--leverage", type=float, required=True); p.add_argument("--index-return", type=float, required=True)
    p = sub.add_parser("systematic-scenario", help="CTA and vol-target model with explicitly supplied capital and rules")
    p.add_argument("--ticker", required=True); p.add_argument("--asof", required=True)
    p.add_argument("--aum-usd", type=float, required=True)
    p.add_argument("--target-vol", type=float, required=True)
    p.add_argument("--max-leverage", type=float, required=True)
    p.add_argument("--vol-lookback", type=int, default=20)
    p.add_argument("--trend-windows", default="20,60,120")
    p.add_argument("--data-dir", default="data")
    p = sub.add_parser("impact-scenario", help="Uncalibrated signed square-root pressure; explicit transmission assumption")
    p.add_argument("--asof", required=True)
    p.add_argument("--transmission", type=float, required=True,
                   help="Scenario fraction of creation-equivalent dollars transmitted to spot, between 0 and 1")
    p.add_argument("--window", type=int, default=20)
    p.add_argument("--data-dir", default="data"); p.add_argument("--output-dir", default="output")
    p = sub.add_parser("legacy-volcontrol", help="Tier1 2024-style max(1m, 3m) volatility targeting scenario")
    p.add_argument("--ticker", required=True); p.add_argument("--asof", required=True)
    p.add_argument("--aum-usd", type=float, required=True)
    p.add_argument("--target-vol", type=float, required=True)
    p.add_argument("--max-leverage", type=float, required=True)
    p.add_argument("--data-dir", default="data")
    p = sub.add_parser("lookthrough", help="Resolve nested fund exposures without doubling reported creations")
    p.add_argument("--fund", required=True); p.add_argument("--holdings", required=True)
    p.add_argument("--output", default="output/fund_lookthrough.csv")
    p = sub.add_parser("attribution", help="Decompose selected observed changes into growth and relative components")
    p.add_argument("--input", default="examples/observed_flows_2026-11-03.csv")
    p.add_argument("--output-dir", default="output")
    p = sub.add_parser("observed-report", help="Chart small attributed source snapshot, no scores")
    p.add_argument("--input", default="examples/observed_flows_2026-11-03.csv")
    p.add_argument("--output", default="output/observed_flow_dashboard.html")
    p = sub.add_parser("research-report", help="Interactive evidence audit from one dated observed issuer-flow extract")
    p.add_argument("--input", default="examples/observed_flows_2026-11-03.csv")
    p.add_argument("--output", default="output/v04_evidence_dashboard.html")
    p = sub.add_parser("build-alpha-panel", help="Assemble real lagged return study; refuses incomplete market caps and total returns")
    p.add_argument("--data-dir", default="data"); p.add_argument("--output-dir", default="output")
    p.add_argument("--start", required=True); p.add_argument("--end", required=True)
    p.add_argument("--supply-csv", help="Concatenated historical official SEC share snapshots")
    p.add_argument("--short-interest-csv", help="Dated, published short-interest POSITIONS; not short-sale volume")
    p = sub.add_parser("alpha-evaluate", help="Genuine walk-forward flow vs controls; requires point-in-time total-return panel")
    p.add_argument("--panel", required=True)
    p.add_argument("--min-train-days", type=int, default=60)
    p.add_argument("--min-names", type=int, default=20)
    p.add_argument("--embargo-sessions", type=int, default=1)
    p.add_argument("--momentum-interaction", action="store_true")
    p.add_argument("--require-supply", action="store_true")
    p.add_argument("--require-short-interest", action="store_true")
    p.add_argument("--output-dir", default="output")
    p = sub.add_parser("alpha-optimize", help="Use OOS predicted returns, measured covariance, transaction costs, and tracking-error limits")
    p.add_argument("--predictions", required=True)
    p.add_argument("--prices", required=True)
    p.add_argument("--asof", required=True)
    p.add_argument("--aum-usd", type=float)
    p.add_argument("--cost-bps", type=float, default=5)
    p.add_argument("--output-dir", default="output")
    p = sub.add_parser("sec-shares", help="SEC reported share-count history; not an issuance-trades feed")
    p.add_argument("--ticker", required=True)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--input-json", help="Previously obtained official SEC CompanyFacts response")
    source.add_argument("--cik", type=int, help="Fetch SEC CompanyFacts online for this verified CIK")
    p.add_argument("--output-dir", default="output")
    p = sub.add_parser("tier1-filing-report", help="November 2026 Tier1 filing and real mirror flow diagnostics")
    p.add_argument("--data-dir", default=str(Path(__file__).resolve().parents[1] / "data"))
    p.add_argument("--output-dir", default="output")
    p = sub.add_parser("official-sources", help="List confirmed official source endpoints without downloading")
    p = sub.add_parser("sec-sync", help="Download official ticker map and filing-dated share facts")
    p.add_argument("--tickers", required=True, help="SEC-listed stock tickers, comma separated")
    p.add_argument("--data-dir", default="data")
    p = sub.add_parser("nport-sync", help="Download genuine SEC N-PORT quarterly archive, hundreds of MB")
    p.add_argument("--quarter", required=True, help="e.g. 2026Q3")
    p.add_argument("--data-dir", default="data")
    p = sub.add_parser("nport-extract", help="Extract named fund from local SEC N-PORT ZIP")
    p.add_argument("--archive", required=True)
    p.add_argument("--fund-name", required=True)
    p.add_argument("--output-dir", default="output")
    p = sub.add_parser("mirror-sync", help="Download third-party issuer-derived ProShares historical NAV JSON, NOT an official issuer feed")
    p.add_argument("--funds", required=True, help="Comma-separated symbols, e.g. UPRO,SPXU,SSO,SDS")
    p.add_argument("--data-dir", default="data")
    p = sub.add_parser("mirror-evaluate", help="Evaluate genuine historical creation-rate forecasts against zero")
    p.add_argument("--start", required=True); p.add_argument("--end", required=True)
    p.add_argument("--span", type=int, default=5); p.add_argument("--data-dir", default="data")
    p.add_argument("--output-dir", default="output")
    p = sub.add_parser("rotation-exposure", help="Hypothetical named-stock exposures when capital switches between funds")
    p.add_argument("--events", required=True)
    p.add_argument("--weights", required=True)
    p.add_argument("--output-dir", default="output")
    p = sub.add_parser("supa-index", help="Show official live SUPA500 index identifier and URL")
    p = sub.add_parser("supa-compare", help="Live-only comparison of SUPA500 NTR against genuine benchmark NTR levels")
    p.add_argument("--index-levels", required=True)
    p.add_argument("--benchmark-levels", required=True)
    p.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    if args.command == "supa-index":
        print(json.dumps(INDEX, indent=2))
    elif args.command == "supa-compare":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        aligned, report = compare_live_ntr(pd.read_csv(args.index_levels), pd.read_csv(args.benchmark_levels))
        aligned.to_csv(out / "supa_live_comparison.csv", index=False)
        store_json(out / "supa_live_comparison.json", report)
        print(json.dumps(report, indent=2))
    elif args.command == "rotation-exposure":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        observed = rotation_exposure(pd.read_csv(args.weights), pd.read_csv(args.events))
        target = out / "rotation_exposure.csv"
        observed.to_csv(target, index=False)
        write_rotation_report(observed, out / "v07_rotation_report.html")
        print(json.dumps({"rows": len(observed), "output": str(target),
            "warning": "Exposure scenarios are not observed flows or predicted stock returns."}, indent=2))
    elif args.command == "mirror-sync":
        for fund in args.funds.split(","):
            report = sync_mirror_fund(fund.strip(), Path(args.data_dir))
            print(json.dumps({"fund": report["fund"], "rows": report["rows"], "last_date": report["last_date"]}, indent=2))
    elif args.command == "mirror-evaluate":
        root = Path(args.data_dir)
        history = pd.read_csv(root / "fund_days.csv")
        out = evaluate_mirror_creation_forecast(history, args.start, args.end, args.span)
        target = Path(args.output_dir); target.mkdir(parents=True, exist_ok=True)
        out.to_csv(target / "mirror_creation_evaluation.csv", index=False)
        print(out.to_string(index=False))
    elif args.command == "tier1-filing-report":
        report = tier1_report(Path(args.data_dir), Path(args.output_dir))
        print(json.dumps(report, indent=2))
    elif args.command == "official-sources":
        print(json.dumps(official_source_manifest(), indent=2))
    elif args.command == "sec-sync":
        print(json.dumps(sync_sec_shares(args.tickers.split(","), Path(args.data_dir)), indent=2))
    elif args.command == "nport-sync":
        print(json.dumps(sync_nport(args.quarter, Path(args.data_dir)), indent=2))
    elif args.command == "nport-extract":
        print(json.dumps(extract_nport_fund_holdings(Path(args.archive), args.fund_name, Path(args.output_dir)), indent=2))
    elif args.command == "research-report":
        research_dashboard(pd.read_csv(args.input), Path(args.output))
        print(f"Report: {args.output}")
    elif args.command == "build-alpha-panel":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        supply = pd.read_csv(args.supply_csv) if args.supply_csv else None
        short_interest = pd.read_csv(args.short_interest_csv) if args.short_interest_csv else None
        panel, report = build_alpha_panel(load_inputs(args.data_dir), args.start, args.end,
                                          supply=supply, short_interest=short_interest)
        if not panel.empty:
            panel.to_csv(out / "alpha_panel.csv", index=False)
        store_json(out / "alpha_panel_coverage.json", report)
        print(json.dumps(report, indent=2))
    elif args.command == "alpha-evaluate":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        predictions, report = walkforward_alpha_test(pd.read_csv(args.panel),
            min_train_days=args.min_train_days, min_names=args.min_names,
            embargo_sessions=args.embargo_sessions,
            require_supply=args.require_supply, require_short_interest=args.require_short_interest,
            momentum_interaction=args.momentum_interaction)
        if not predictions.empty:
            predictions.to_csv(out / "alpha_oos_predictions.csv", index=False)
        store_json(out / "alpha_oos_report.json", report)
        print(json.dumps(report, indent=2))
    elif args.command == "alpha-optimize":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        preds = pd.read_csv(args.predictions)
        if "signal_asof" not in preds:
            raise ValueError("Expected signal_asof in predictions")
        preds = preds[pd.to_datetime(preds.signal_asof).eq(pd.Timestamp(args.asof))]
        if preds.empty:
            raise ValueError("No actual out-of-sample predictions for requested signal date")
        weights, info = optimize_expected_alpha(preds, read_table(args.prices, (
            "date", "ticker", "total_return_close")), args.asof,
            aum_usd=args.aum_usd, one_way_cost_bps=args.cost_bps)
        weights.to_csv(out / "research_alpha_weights.csv", index=False)
        store_json(out / "research_alpha_diagnostics.json", info)
        print(json.dumps(info, indent=2))
    elif args.command == "sec-shares":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        shares, provenance = load_or_fetch_companyfacts(args.ticker,
            source_json=args.input_json, cik=args.cik)
        shares.to_csv(out / f"{args.ticker.upper()}_sec_shares.csv", index=False)
        store_json(out / f"{args.ticker.upper()}_sec_provenance.json", provenance)
        print(json.dumps(provenance, indent=2))
    elif args.command == "capture-proshares":
        print(json.dumps(import_proshares(args.fund, Path(args.data_dir)), indent=2))
    elif args.command == "capture-ivv":
        print(json.dumps(import_ishares_ivv(Path(args.data_dir), estimate_nav=args.estimate_nav), indent=2))
    elif args.command == "inspect-stock":
        print(json.dumps(inspect_stock_flow(args.ticker), indent=2))
    elif args.command == "prices":
        tickers = [t.strip().upper() for t in args.symbols.split(",") if t.strip()]
        print(json.dumps(fetch_twelvedata_prices(tickers, Path(args.data_dir), args.start, args.end), indent=2))
    elif args.command == "benchmark-from-holdings":
        data = Path(args.data_dir)
        h = pd.read_csv(data / "holdings.csv")
        h = h[h.fund.eq(args.fund.upper())]
        if h.empty:
            raise ValueError("No holdings loaded for that fund")
        h = h[h["asof"].eq(h["asof"].max())]
        if args.sector_map:
            sectors = pd.read_csv(args.sector_map)[["ticker", "sector"]]
            h = h.drop(columns="sector", errors="ignore").merge(sectors, on="ticker", how="left")
        if "sector" not in h or h.sector.isna().any():
            raise ValueError("Real sector classifications are required; provide --sector-map ticker,sector")
        b = h[["asof", "ticker", "weight", "sector"]].copy()
        b.weight = b.weight / b.weight.sum()
        b.to_csv(data / "benchmark.csv", index=False)
        print(f"Wrote {len(b)} issuer-derived benchmark constituents, as of {b['asof'].iloc[0]}")
    elif args.command == "signal":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        data = load_inputs(args.data_dir)
        signal, diag = create_signal(data, args.asof)
        signal.to_csv(out / "signal.csv", index=False)
        weights, info = None, None
        if signal.score.notna().all():
            if not 0 < args.max_participation <= 1:
                raise ValueError("ADV participation assumption must be between zero and one")
            weights, info = construct_portfolio(signal, data["prices"], args.asof,
                                                replace(Config(), max_participation=args.max_participation),
                                                aum_usd=args.aum_usd)
            weights.to_csv(out / "research_weights.csv", index=False)
            store_json(out / "portfolio_diagnostics.json", info)
        else:
            diag["portfolio_blocked"] = "Partial coverage. No missing score treated as zero."
        diag["momentum_alignment"] = momentum_alignment(signal, data["prices"], args.asof)
        store_json(out / "signal_diagnostics.json", diag)
        signal_report(signal, diag, out / "signal_dashboard.html", weights, info)
        print(json.dumps({**diag, "portfolio": info}, indent=2))
    elif args.command == "audit":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        report = audit_inputs(load_inputs(args.data_dir), args.asof)
        store_json(out / "data_audit.json", report)
        print(json.dumps(report, indent=2))
    elif args.command == "backtest":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        result, summary = walk_forward(load_inputs(args.data_dir), args.start, args.end, args.cost_bps)
        result.to_csv(out / "backtest.csv", index=False)
        store_json(out / "backtest_diagnostics.json", summary)
        print(json.dumps(summary, indent=2))
    elif args.command == "evaluate-creations":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        fund_days = read_table(Path(args.data_dir) / "fund_days.csv",
                               ("date", "fund", "nav", "shares_outstanding"))
        rows, report = evaluate_creation_forecast(fund_days)
        rows.to_csv(out / "creation_forecast_evaluation.csv", index=False)
        store_json(out / "creation_forecast_evaluation.json", report)
        print(json.dumps(report, indent=2))
    elif args.command == "test-incremental":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        panel, coverage = make_forward_panel(load_inputs(args.data_dir), args.start, args.end)
        result = test_incremental_flow_premium(panel)
        panel.to_csv(out / "forward_signal_panel.csv", index=False)
        store_json(out / "incremental_factor_test.json", {**coverage, **result})
        print(json.dumps({**coverage, **result}, indent=2))
    elif args.command == "leveraged-reset":
        print(json.dumps(leveraged_reset_estimate(args.nav, args.shares, args.leverage, args.index_return), indent=2))
    elif args.command == "systematic-scenario":
        prices = read_table(Path(args.data_dir) / "prices.csv", ("date", "ticker", "close", "volume"))
        windows = tuple(int(x) for x in args.trend_windows.split(","))
        print(json.dumps(systematic_scenario(prices, args.ticker, args.asof,
                                              aum_usd=args.aum_usd, target_vol=args.target_vol,
                                              max_leverage=args.max_leverage,
                                              vol_lookback=args.vol_lookback,
                                              trend_windows=windows), indent=2))
    elif args.command == "impact-scenario":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        inputs = load_inputs(args.data_dir)
        signal, diagnostics = create_signal(inputs, args.asof)
        scenario = square_root_pressure(signal, inputs["prices"], args.asof,
                                        transmission_fraction=args.transmission, window=args.window)
        scenario.to_csv(out / "impact_scenario.csv", index=False)
        store_json(out / "impact_scenario.json", {
            "asof": args.asof,
            "transmission_fraction_assumption": args.transmission,
            "names_with_inputs": int(scenario.pressure_proxy_vol_scaled.notna().sum()),
            "benchmark_names": len(scenario),
            "source_coverage": diagnostics["funds_used"],
            "meaning": "Volatility-scaled signed sqrt(Q/ADV), no fitted impact coefficient; NOT forecast returns or observed trades.",
        })
        print(f"Written {len(scenario)} scenario rows. Missing inputs remain blank.")
    elif args.command == "legacy-volcontrol":
        prices = read_table(Path(args.data_dir) / "prices.csv", ("date", "ticker", "close", "volume"))
        result = legacy_vol_control(prices, args.ticker, args.asof, aum_usd=args.aum_usd,
                                    target_volatility=args.target_vol, leverage_cap=args.max_leverage)
        print(json.dumps(result, indent=2))
    elif args.command == "lookthrough":
        exposures = lookthrough_exposure(pd.read_csv(args.holdings), args.fund)
        out = Path(args.output); out.parent.mkdir(parents=True, exist_ok=True)
        exposures.to_csv(out, index=False)
        print(f"Written {len(exposures)} security exposures; NOT transaction estimates")
    elif args.command == "attribution":
        out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
        rows, report = decompose_holdings_changes(pd.read_csv(args.input))
        rows.to_csv(out / "observed_attribution.csv", index=False)
        store_json(out / "observed_attribution.json", report)
        attribution_report(rows, report, out / "flow_decomposition_v02.html")
        print(json.dumps(report, indent=2))
    elif args.command == "observed-report":
        observed_report(pd.read_csv(args.input), Path(args.output))
        print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
