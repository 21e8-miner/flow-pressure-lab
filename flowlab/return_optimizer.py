"""Portfolio optimization on *calibrated return predictions*, not raw flow ranks."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .core import Config


def optimize_expected_alpha(predictions: pd.DataFrame, prices: pd.DataFrame, asof: str,
                            *, previous_weights: pd.Series | None = None,
                            aum_usd: float | None = None,
                            one_way_cost_bps: float = 5,
                            risk_aversion: float = 10,
                            cfg: Config = Config(),
                            risk_sessions: int = 120) -> tuple[pd.DataFrame, dict]:
    """Long-only, sector-neutral alpha optimization with covariance/turnover costs.

    Alpha units: forecast next-session *excess return*, decimal. Requires real
    adjusted historical total-return closes. Does not validate signal quality.
    """
    required = {"ticker", "sector", "benchmark_weight", "pred_with_flow", "adv20_usd"}
    if not required.issubset(predictions.columns):
        raise ValueError(f"Missing expected-alpha inputs: {sorted(required - set(predictions.columns))}")
    if not {"ticker", "date", "total_return_close"}.issubset(prices.columns):
        raise ValueError("Risk data needs historical date,ticker,total_return_close")
    if not np.isfinite([one_way_cost_bps, risk_aversion]).all() or min(one_way_cost_bps, risk_aversion) < 0:
        raise ValueError("Risk aversion and assumed trading cost must be finite and nonnegative")
    if risk_sessions < 60:
        raise ValueError("Need at least sixty real covariance observations")
    t = pd.Timestamp(asof).normalize()
    s = predictions.sort_values("ticker").reset_index(drop=True).copy()
    if s.ticker.duplicated().any():
        raise ValueError("Duplicate stock predictions")
    for field in ("benchmark_weight", "pred_with_flow", "adv20_usd"):
        if not np.isfinite(s[field].to_numpy(dtype=float)).all():
            raise ValueError(f"Missing {field}")
    if not np.isclose(s.benchmark_weight.sum(), 1, atol=1e-4):
        raise ValueError("Incomplete benchmark weights")
    if s.adv20_usd.le(0).any() or s.benchmark_weight.lt(0).any():
        raise ValueError("Negative benchmark weights or nonpositive observed ADV")
    p = prices[prices.date.le(t)].pivot(index="date", columns="ticker", values="total_return_close")
    if not set(s.ticker).issubset(p.columns):
        raise ValueError("Missing stocks in adjusted price history")
    hist = p[s.ticker].sort_index().tail(risk_sessions + 1)
    if hist.empty or hist.index[-1] != t:
        raise ValueError("Risk price history does not reach the requested signal close")
    if len(hist) < risk_sessions + 1 or hist.isna().any().any() or hist.le(0).any().any():
        raise ValueError("Insufficient complete adjusted-price covariance history")
    ret = hist.pct_change(fill_method=None).iloc[1:].to_numpy(dtype=float)
    cov = np.cov(ret, rowvar=False)
    cov = .9 * cov + .1 * np.diag(np.diag(cov))
    # Regularize even flat synthetic fixtures so SLSQP is well posed.
    cov += np.eye(len(s)) * 1e-10
    b = s.benchmark_weight.to_numpy(dtype=float)
    if previous_weights is None:
        prev = b.copy()
    else:
        prev = previous_weights.reindex(s.ticker).to_numpy(dtype=float)
        if not np.isfinite(prev).all() or not np.isclose(prev.sum(), 1, atol=1e-6):
            raise ValueError("Complete previous actual holdings required")
    alpha = s.pred_with_flow.to_numpy(dtype=float)
    limits = [(-min(cfg.max_weight_tilt, float(w)), min(cfg.max_weight_tilt, 1-float(w))) for w in b]
    if aum_usd is not None:
        if not np.isfinite(aum_usd) or aum_usd <= 0 or not 0 < cfg.max_participation <= 1:
            raise ValueError("Positive AUM and valid ADV limit required")
        trade_limit = cfg.max_participation * s.adv20_usd.to_numpy(dtype=float) / aum_usd
        limits = [(max(lo, prev[i]-b[i]-trade_limit[i]),
                   min(hi, prev[i]-b[i]+trade_limit[i]))
                  for i, (lo, hi) in enumerate(limits)]
        if any(lo > hi for lo, hi in limits):
            raise ValueError("Position and liquidity constraints conflict")
    sector_constraints = []
    for sector in sorted(s.sector.unique()):
        idx = np.flatnonzero(s.sector.to_numpy() == sector)
        jacobian = np.isin(np.arange(len(s)), idx).astype(float)
        sector_constraints.append({"type": "eq", "fun": lambda d, i=idx: float(d[i].sum()),
                                   "jac": lambda d, j=jacobian: j})
    max_var = cfg.target_tracking_error**2 / 252
    sector_constraints.append({"type": "ineq",
                               "fun": lambda d: float(max_var - d @ cov @ d),
                               "jac": lambda d: -2 * cov @ d})
    cost = one_way_cost_bps / 10000
    epsilon = 1e-9
    def objective(d):
        traded = d + b - prev
        return (-alpha @ d + .5 * risk_aversion * (d @ cov @ d) +
                cost * (np.sqrt(traded * traded + epsilon * epsilon) - epsilon).sum())
    def derivative(d):
        traded = d + b - prev
        return (-alpha + risk_aversion * cov @ d + cost * traded /
                np.sqrt(traded * traded + epsilon * epsilon))
    x0 = np.clip(prev-b, [lo for lo, _ in limits], [hi for _, hi in limits])
    if any(abs(np.sum(x0[s.sector.to_numpy().astype(str) == sec])) > 1e-7 for sec in s.sector.unique()):
        x0 = np.zeros(len(s))
    opt = minimize(objective, x0, jac=derivative, constraints=sector_constraints,
                   bounds=limits, method="SLSQP", options={"ftol": 1e-13, "maxiter": 1000})
    if not opt.success:
        raise RuntimeError(f"Expected-return optimizer did not converge: {opt.message}")
    d = opt.x
    if abs(d.sum()) > 1e-6 or np.any(b + d < -1e-9):
        raise RuntimeError("Optimizer violated long-only budget")
    te = float(np.sqrt(252 * max(d @ cov @ d, 0)))
    if te > cfg.target_tracking_error + 1e-6:
        raise RuntimeError("Optimizer violated tracking-error constraint")
    traded = d + b - prev
    if aum_usd is not None and np.any(np.abs(traded) * aum_usd > cfg.max_participation * s.adv20_usd.to_numpy() + 1e-6):
        raise RuntimeError("Optimizer violated ADV participation")
    s["tilt"] = d
    s["target_weight"] = b + d
    info = {"status": "calibrated_alpha_optimization_scenario",
            "asof": str(t.date()), "risk_sessions": risk_sessions,
            "ex_ante_tracking_error": te,
            "expected_gross_active_return_fraction": float(alpha @ d),
            "assumed_one_way_trading_cost_fraction": float(cost * np.abs(traded).sum()),
            "expected_active_return_less_assumed_cost_fraction": float(alpha @ d - cost * np.abs(traded).sum()),
            "one_way_turnover": float(np.abs(traded).sum() / 2),
            "active_share": float(np.abs(d).sum() / 2),
            "estimated_risk_penalty_fraction": float(.5 * risk_aversion * d @ cov @ d),
            "warning": "Model-based expected return is NOT verified future alpha; cost assumption omits slippage, market impact, borrow and taxes."}
    return s, info
