"""Observable coverage and clock diagnostics for a normalized research dataset."""

from __future__ import annotations

import pandas as pd

from .core import Config, asof_benchmark, asof_holdings, asof_liquidity, available_inputs, observed_fund_flows, forecast_fund_flows


def audit_inputs(data: dict[str, pd.DataFrame], asof: str, cfg: Config = Config()) -> dict:
    """Report whether the ingredients exist; never substitute missing values."""
    today = pd.Timestamp(asof).normalize()
    observed = available_inputs(data, today)
    report: dict = {"signal_date": str(today.date()), "status": "blocked", "checks": {}, "warnings": []}
    c = report["checks"]
    for name, frame in observed.items():
        if name in {"fund_days", "holdings", "benchmark"} and "published_at" not in data[name]:
            report["warnings"].append(f"{name}: no precise publication time; same-date records withheld")
        c[name + "_available_rows"] = len(frame)
    for name, columns in {"fund_days": ["fund", "date"], "holdings": ["fund", "asof", "ticker"],
                          "prices": ["ticker", "date"], "benchmark": ["asof", "ticker"]}.items():
        c[name + "_duplicates"] = int(observed[name].duplicated(columns).sum())
    try:
        flows = forecast_fund_flows(observed_fund_flows(observed["fund_days"]), today, cfg)
        c["forecastable_funds"] = sorted(flows.fund.tolist())
    except ValueError as error:
        c["flow_failure"] = str(error)
        flows = pd.DataFrame({"fund": []})
    try:
        holdings = asof_holdings(observed["holdings"], today, cfg)
        valid = set(flows.fund) & set(holdings.fund)
        c["funds_with_forecasts_and_holdings"] = sorted(valid)
    except ValueError as error:
        c["holdings_failure"] = str(error)
        valid = set()
        holdings = pd.DataFrame({"ticker": []})
    try:
        benchmark = asof_benchmark(observed["benchmark"], today, cfg)
        c["benchmark_names"] = len(benchmark)
    except ValueError as error:
        c["benchmark_failure"] = str(error)
        benchmark = pd.DataFrame({"ticker": []})
    try:
        liquidity = asof_liquidity(observed["prices"], today, cfg)
        c["names_with_observed_ADV"] = len(liquidity)
    except ValueError as error:
        c["liquidity_failure"] = str(error)
        liquidity = pd.DataFrame({"ticker": []})
    match = set(benchmark.ticker) & set(holdings.loc[holdings.fund.isin(valid), "ticker"]) & set(liquidity.ticker)
    c["benchmark_names_with_valid_pressure"] = len(match)
    c["missing_names"] = sorted(set(benchmark.ticker) - match)
    c["complete_benchmark_coverage"] = len(benchmark) > 0 and len(match) == len(benchmark)
    if c["complete_benchmark_coverage"] and valid and not any(c[name + "_duplicates"] for name in
                                                              ("fund_days", "holdings", "prices", "benchmark")):
        report["status"] = "inputs present; model and optimizer still must validate"
    return report
