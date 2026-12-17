"""Point-in-time, cross-sectional out-of-sample tests of marginal flow information."""

from __future__ import annotations

import numpy as np
import pandas as pd

BASE_FEATURES = ("momentum20", "log_market_cap", "log_adv", "turnover_ratio")
FLOW_FEATURES = ("flow_pressure",)
REQUIRED = {
    "signal_asof", "entry_date", "exit_date", "ticker", "sector",
    "benchmark_weight", "flow_pressure", "momentum20", "market_cap_usd",
    "adv20_usd", "total_return_entry", "total_return_exit",
}


def prepare_alpha_panel(frame: pd.DataFrame, *, min_names: int = 20) -> pd.DataFrame:
    """Validate a dated point-in-time panel without manufacturing missing observations.

    Entry/exit prices must be sourced from an actual total-return-adjusted history.
    Any optional supply or short-interest feature is an *as-of proxy*, not observed
    shares sold into passive fund orders.
    """
    missing = REQUIRED.difference(frame.columns)
    if missing:
        raise ValueError(f"Alpha panel missing {sorted(missing)}")
    p = frame.copy()
    for name in ("signal_asof", "entry_date", "exit_date", "flow_available_on",
                 "supply_available_on", "short_interest_available_on"):
        if name in p:
            p[name] = pd.to_datetime(p[name], errors="raise").dt.normalize()
    if p.duplicated(["signal_asof", "ticker"]).any():
        raise ValueError("Duplicate stock-signal-date observations")
    if p["sector"].isna().any() or p["ticker"].isna().any():
        raise ValueError("A sector and ticker are required for each observation")
    numeric = ("benchmark_weight", "flow_pressure", "momentum20", "market_cap_usd",
               "adv20_usd", "total_return_entry", "total_return_exit")
    for feature in ("issuance_ratio", "short_interest_ratio"):
        if feature in p:
            numeric += (feature,)
    for field in numeric:
        p[field] = pd.to_numeric(p[field], errors="raise")
    if not np.isfinite(p[list(numeric)].to_numpy(dtype=float)).all():
        raise ValueError("Missing/nonfinite numeric values are not valid alpha observations")
    if (p["entry_date"] <= p["signal_asof"]).any() or (p["exit_date"] <= p["entry_date"]).any():
        raise ValueError("Realized return dates must occur after the signal and execution")
    for feature, clock in (("flow_pressure", "flow_available_on"),
                           ("issuance_ratio", "supply_available_on"),
                           ("short_interest_ratio", "short_interest_available_on")):
        if feature in p and clock not in p:
            raise ValueError(f"{feature} needs explicit {clock} to demonstrate as-of availability")
        if clock in p and (p[clock].isna().any() or (p[clock] > p["signal_asof"]).any()):
            raise ValueError(f"Future or missing publication clock for {clock}")
    if (p[["market_cap_usd", "adv20_usd", "total_return_entry", "total_return_exit"]] <= 0).any().any():
        raise ValueError("Market cap, ADV, and adjusted total-return prices must be positive")
    if p["benchmark_weight"].lt(0).any():
        raise ValueError("Benchmark weights must be nonnegative")
    if "short_interest_ratio" in p and p.short_interest_ratio.lt(0).any():
        raise ValueError("Short-interest ratio must be nonnegative")
    for date, group in p.groupby("signal_asof"):
        if len(group) < min_names:
            raise ValueError(f"{date.date()}: incomplete cross-section, fewer than {min_names} names")
        if not np.isclose(group.benchmark_weight.sum(), 1, atol=1e-4):
            raise ValueError(f"{date.date()}: benchmark weight coverage must sum to one")
        if len(group.entry_date.unique()) != 1 or len(group.exit_date.unique()) != 1:
            raise ValueError(f"{date.date()}: all stocks must share the same execution/realization window")
    p["stock_total_return"] = p.total_return_exit / p.total_return_entry - 1
    p["weighted_stock_return"] = p.benchmark_weight * p.stock_total_return
    p["benchmark_total_return"] = p.groupby("signal_asof").weighted_stock_return.transform("sum")
    p = p.drop(columns="weighted_stock_return")
    p["forward_excess_return"] = p.stock_total_return - p.benchmark_total_return
    p["log_market_cap"] = np.log(p.market_cap_usd)
    p["log_adv"] = np.log(p.adv20_usd)
    p["turnover_ratio"] = p.adv20_usd / p.market_cap_usd
    p["flow_x_momentum"] = p.flow_pressure * p.momentum20
    if "issuance_ratio" in p:
        p["flow_x_issuance"] = p.flow_pressure * p.issuance_ratio
    if "short_interest_ratio" in p:
        p["flow_x_short_interest"] = p.flow_pressure * p.short_interest_ratio
    return p.sort_values(["signal_asof", "ticker"]).reset_index(drop=True)


def _rank_ic(prediction: np.ndarray, realized: np.ndarray) -> float | None:
    x = pd.Series(prediction).rank().to_numpy()
    y = pd.Series(realized).rank().to_numpy()
    if np.std(x) == 0 or np.std(y) == 0:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def _quintile_spread(prediction: np.ndarray, realized: np.ndarray) -> float | None:
    if len(prediction) < 20:
        return None
    n = max(1, len(prediction) // 5)
    order = np.argsort(prediction, kind="stable")
    return float(realized[order[-n:]].mean() - realized[order[:n]].mean())


def _fit_ridge(train: pd.DataFrame, test: pd.DataFrame, features: tuple[str, ...],
               penalty: float) -> np.ndarray:
    # Only training observations determine normalization and fitted coefficients.
    x = train[list(features)].to_numpy(dtype=float)
    z = test[list(features)].to_numpy(dtype=float)
    avg, sd = x.mean(axis=0), x.std(axis=0)
    sd = np.where(sd > 0, sd, 1)
    x, z = (x - avg) / sd, (z - avg) / sd
    sectors = sorted(set(train.sector.astype(str)) | set(test.sector.astype(str)))
    sector_cols = sectors[1:]
    if sector_cols:
        x = np.column_stack([x] + [(train.sector.to_numpy() == sector).astype(float)
                                     for sector in sector_cols])
        z = np.column_stack([z] + [(test.sector.to_numpy() == sector).astype(float)
                                     for sector in sector_cols])
    y = train.forward_excess_return.to_numpy(dtype=float)
    ybar = float(y.mean())
    reg = np.eye(x.shape[1]) * len(train) * penalty
    beta = np.linalg.solve(x.T @ x + reg, x.T @ (y - ybar))
    return z @ beta + ybar


def walkforward_alpha_test(panel: pd.DataFrame, *, min_train_days: int = 60,
                           min_names: int = 20, embargo_sessions: int = 1,
                           rolling_train_days: int = 252, ridge_penalty: float = 0.05,
                           require_supply: bool = False,
                           require_short_interest: bool = False,
                           momentum_interaction: bool = False) -> tuple[pd.DataFrame, dict]:
    """Compare full flow model against identical controls without flow.

    The walk-forward model sees only labels whose exit was BEFORE the test
    signal, plus an explicit signal-date embargo. A backtest using this method
    is observational; it makes no causal or live-return claim.
    """
    if min_train_days < 5 or min_names < 5 or embargo_sessions < 0 or rolling_train_days < min_train_days:
        raise ValueError("Invalid training window or embargo")
    if ridge_penalty < 0 or not np.isfinite(ridge_penalty):
        raise ValueError("Ridge penalty must be finite and nonnegative")
    p = prepare_alpha_panel(panel, min_names=min_names)
    if require_supply and "issuance_ratio" not in p:
        raise ValueError("Supply interaction requested but no point-in-time issuance column supplied")
    if require_short_interest and "short_interest_ratio" not in p:
        raise ValueError("Short-interest interaction requested but no point-in-time short-interest column supplied")
    controls = BASE_FEATURES
    full = BASE_FEATURES + FLOW_FEATURES
    if momentum_interaction:
        full += ("flow_x_momentum",)
    if require_supply:
        controls += ("issuance_ratio",)
        full += ("issuance_ratio", "flow_x_issuance")
    if require_short_interest:
        controls += ("short_interest_ratio",)
        full += ("short_interest_ratio", "flow_x_short_interest")
    days = pd.DatetimeIndex(sorted(p.signal_asof.unique()))
    out = []
    skipped = {"insufficient_training_days": 0, "unavailable_training_labels": 0}
    for i, day in enumerate(days):
        # Signal-date embargo is additional to the exit-date condition.
        eligible_days = days[:max(0, i - embargo_sessions)]
        if not len(eligible_days):
            continue
        cutoff = eligible_days[-1]
        train = p[p.signal_asof.isin(eligible_days) & p.exit_date.lt(day)].copy()
        training_dates = pd.DatetimeIndex(sorted(train.signal_asof.unique()))
        if len(training_dates) < min_train_days:
            skipped["insufficient_training_days"] += 1
            continue
        train = train[train.signal_asof.isin(training_dates[-rolling_train_days:])]
        if train.exit_date.max() >= day or train.signal_asof.max() > cutoff:
            raise ValueError("Training leakage: at least one label unavailable on test date")
        test = p[p.signal_asof.eq(day)].copy()
        pred_base = _fit_ridge(train, test, controls, ridge_penalty)
        pred_flow = _fit_ridge(train, test, full, ridge_penalty)
        test["pred_controls"] = pred_base
        test["pred_with_flow"] = pred_flow
        test["trained_through"] = train.signal_asof.max()
        test["latest_training_exit"] = train.exit_date.max()
        test["n_training_dates"] = len(training_dates[-rolling_train_days:])
        out.append(test)
    predictions = pd.concat(out, ignore_index=True) if out else pd.DataFrame()
    report = {
        "status": "out_of_sample_predictions" if not predictions.empty else "INSUFFICIENT VERIFIED HISTORY",
        "input_signal_dates": len(days),
        "out_of_sample_days": int(predictions.signal_asof.nunique()) if not predictions.empty else 0,
        "skipped": skipped,
        "controls": list(controls) + ["sector fixed effects"], "flow_features": [field for field in full if field not in controls],
        "train_min_days": min_train_days, "rolling_train_days": rolling_train_days,
        "embargo_signal_sessions": embargo_sessions,
        "require_label_exit_before_signal": True,
        "ranking_and_spread": "unweighted cross-sectional ranks and top-bottom quintiles; NOT a net-of-cost portfolio",
        "limitations": "Not causal; adjusted-return data, market caps and point-in-time publication clocks must be independently audited. No borrow, slippage, market impact or optimizer constraints modeled.",
    }
    if not predictions.empty:
        daily = []
        for day, group in predictions.groupby("signal_asof"):
            y = group.forward_excess_return.to_numpy(dtype=float)
            a = group.pred_with_flow.to_numpy(dtype=float)
            b = group.pred_controls.to_numpy(dtype=float)
            daily.append({"day": day, "flow_rank_ic": _rank_ic(a, y),
                          "controls_rank_ic": _rank_ic(b, y),
                          "flow_quintile_spread": _quintile_spread(a, y),
                          "controls_quintile_spread": _quintile_spread(b, y)})
        metrics = pd.DataFrame(daily)
        for key in ("rank_ic", "quintile_spread"):
            flow, base = metrics[f"flow_{key}"], metrics[f"controls_{key}"]
            report[f"mean_flow_{key}"] = float(flow.mean()) if flow.notna().any() else None
            report[f"mean_controls_{key}"] = float(base.mean()) if base.notna().any() else None
            report[f"incremental_{key}"] = (float((flow - base).mean())
                                                if (flow - base).notna().any() else None)
        report["testing_sessions"] = len(metrics)
    return predictions, report
