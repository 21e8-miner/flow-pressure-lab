"""Research-only transmission and rule-based exposure diagnostics.

Sources inform model families, not Tier1's undisclosed parameter choices.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def square_root_pressure(signal: pd.DataFrame, prices: pd.DataFrame, asof: str,
                         *, transmission_fraction: float, window: int = 20) -> pd.DataFrame:
    """Volatility-scaled square-root demand proxy, without an impact coefficient.

    `transmission_fraction` is a stated scenario, never an estimated ETF fill rate.
    Input signal must have forecast_demand_usd and ticker. No missing stock silently
    becomes zero demand. Output is NOT a stock return or executable trade prediction.
    """
    if not np.isfinite(transmission_fraction) or not 0 <= transmission_fraction <= 1:
        raise ValueError("transmission_fraction must be a user-stated value from 0 to 1")
    if window < 10:
        raise ValueError("window must be at least 10 trading sessions")
    if signal.ticker.duplicated().any():
        raise ValueError("Duplicate signal ticker")
    t = pd.Timestamp(asof).normalize()
    p = prices[prices.date.le(t)].sort_values(["ticker", "date"])
    if p.duplicated(["ticker", "date"]).any():
        raise ValueError("Duplicate stock price records")
    rows = []
    for ticker, group in p.groupby("ticker"):
        if len(group) < window + 1:
            continue
        tail = group.tail(window + 1)
        if tail.date.iloc[-1] != t or tail.close.le(0).any() or tail.volume.le(0).any():
            continue
        ret = tail.close.pct_change(fill_method=None).iloc[1:]
        sigma = float(ret.std(ddof=1))
        adv = float((tail.iloc[-window:].close * tail.iloc[-window:].volume).mean())
        if np.isfinite(sigma) and sigma > 0 and np.isfinite(adv) and adv > 0:
            rows.append({"ticker": ticker, "sigma_daily": sigma, "adv_usd": adv})
    market = pd.DataFrame(rows, columns=["ticker", "sigma_daily", "adv_usd"])
    result = signal[["ticker", "forecast_demand_usd"]].merge(market, on="ticker", how="left")
    result[["sigma_daily", "adv_usd"]] = result[["sigma_daily", "adv_usd"]].astype(float)
    q = result.forecast_demand_usd.astype(float) * transmission_fraction
    result["scenario_transmitted_usd"] = q
    result["signed_sqrt_participation"] = np.sign(q) * np.sqrt(q.abs() / result.adv_usd)
    result["pressure_proxy_vol_scaled"] = result.sigma_daily * result.signed_sqrt_participation
    result["asof"] = t.date().isoformat()
    result["transmission_fraction_assumption"] = transmission_fraction
    return result


def legacy_vol_control(prices: pd.DataFrame, ticker: str, asof: str, *,
                       aum_usd: float, target_volatility: float, leverage_cap: float,
                       short_window: int = 21, long_window: int = 63) -> dict:
    """Scenario using max(short, long) realized vol, documented in Tier1's 2024 deck.

    We do not infer actual vol-control industry AUM, targets or execution times.
    AUM is capital immediately BEFORE the most recent return, not today's NAV.
    """
    if any(not np.isfinite(v) or v <= 0 for v in (aum_usd, target_volatility, leverage_cap)):
        raise ValueError("AUM, target volatility and leverage cap must be positive finite numbers")
    if short_window < 2 or long_window <= short_window:
        raise ValueError("Require 2 <= short_window < long_window")
    t = pd.Timestamp(asof).normalize()
    p = prices[(prices.ticker == ticker.upper()) & prices.date.le(t)].sort_values("date")
    if p.date.duplicated().any():
        raise ValueError("Duplicate ticker close dates")
    if len(p) < long_window + 2 or p.date.iloc[-1] != t or p.close.le(0).any():
        raise ValueError(f"Need {long_window + 2} dated prices including the as-of close")
    px = p.close.to_numpy(dtype=float)
    r = px[1:] / px[:-1] - 1
    def vol_segment(values: np.ndarray) -> float:
        return float(np.std(values, ddof=1) * np.sqrt(252))
    short_now = vol_segment(r[-short_window:])
    long_now = vol_segment(r[-long_window:])
    short_prev = vol_segment(r[-short_window - 1:-1])
    long_prev = vol_segment(r[-long_window - 1:-1])
    observed = [short_now, long_now, short_prev, long_prev]
    if not all(np.isfinite(v) and v > 0 for v in observed):
        raise ValueError("Nonpositive or undefined trailing realized volatility")
    binding_now = "short" if short_now >= long_now else "long"
    binding_prev = "short" if short_prev >= long_prev else "long"
    leverage_now = min(target_volatility / max(short_now, long_now), leverage_cap)
    leverage_prev = min(target_volatility / max(short_prev, long_prev), leverage_cap)
    daily_return = float(r[-1])
    # Previous underlying notional drifts with the index while equity NAV
    # changes with previous leverage; target rebalancing is the difference.
    nav_after_return = aum_usd * (1 + leverage_prev * daily_return)
    if nav_after_return <= 0:
        raise ValueError("Scenario portfolio has exhausted its equity capital")
    drifted_notional = aum_usd * leverage_prev * (1 + daily_return)
    target_notional = nav_after_return * leverage_now
    return {
        "ticker": ticker.upper(), "asof": t.date().isoformat(),
        "short_window": short_window, "long_window": long_window,
        "observed_short_vol_now": short_now, "observed_long_vol_now": long_now,
        "observed_short_vol_previous": short_prev, "observed_long_vol_previous": long_prev,
        "binding_window_now": binding_now, "binding_window_previous": binding_prev,
        "observed_last_return": daily_return,
        "scenario_prior_aum_usd": aum_usd,
        "scenario_target_volatility": target_volatility,
        "scenario_max_leverage": leverage_cap,
        "exposure_multiple_before": leverage_prev,
        "exposure_multiple_after": leverage_now,
        "target_notional_usd": target_notional,
        "drifted_prior_notional_usd": drifted_notional,
        "scenario_rebalance_usd": target_notional - drifted_notional,
        "interpretation": "Hypothetical one-asset volatility-control rebalancing. Not Tier1 fund holdings, realized investor flows, or evidence of spot execution.",
    }


def lookthrough_exposure(holdings: pd.DataFrame, root_fund: str) -> pd.DataFrame:
    """Economic exposures of fund-of-funds; never incremental traded shares.

    Columns: fund, asset_id, asset_type (STOCK/FUND/CASH), weight.
    Fund-of-funds look-through is for allocation *exposure* only. Do not add
    parent-fund and child-ETF creations as separate purchases.
    """
    required = {"fund", "asset_id", "asset_type", "weight"}
    if not required.issubset(holdings.columns):
        raise ValueError(f"Holdings require {sorted(required)}")
    if holdings.duplicated(["fund", "asset_id", "asset_type"]).any():
        raise ValueError("Duplicate asset inside fund")
    if holdings.weight.isna().any() or not np.isfinite(holdings.weight).all():
        raise ValueError("Weights must be finite")
    if holdings.weight.lt(0).any() or holdings.weight.gt(1).any():
        raise ValueError("Weights must be between zero and one")
    if (~holdings.asset_type.isin(["STOCK", "FUND", "CASH"])).any():
        raise ValueError("asset_type must be STOCK, FUND, or CASH")
    if holdings.groupby("fund").weight.sum().gt(1 + 1e-8).any():
        raise ValueError("Fund asset weights exceed 100%")
    funds = {fund: grp for fund, grp in holdings.groupby("fund")}
    if root_fund not in funds:
        raise ValueError("Root fund has no disclosed holdings")
    leaves: dict[str, float] = {}
    def visit(fund: str, allocation: float, path: tuple[str, ...]) -> None:
        if fund in path:
            raise ValueError("Cycle in fund-of-funds holdings: " + " -> ".join((*path, fund)))
        if fund not in funds:
            raise ValueError("Missing child fund disclosure: " + fund)
        for row in funds[fund].itertuples(index=False):
            amount = allocation * row.weight
            if row.asset_type == "FUND":
                visit(row.asset_id, amount, (*path, fund))
            elif row.asset_type == "STOCK":
                leaves[row.asset_id] = leaves.get(row.asset_id, 0.0) + amount
    visit(root_fund, 1.0, ())
    return pd.DataFrame([{"ticker": ticker, "economic_weight": weight}
                         for ticker, weight in sorted(leaves.items())],
                        columns=["ticker", "economic_weight"])
