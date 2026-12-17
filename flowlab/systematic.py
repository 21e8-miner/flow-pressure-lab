"""Transparent CTA and volatility-targeting scenarios using supplied, dated market data.

Outputs are hypothetical index-equivalent rebalances, never investor flows or trades.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def systematic_scenario(prices: pd.DataFrame, ticker: str, asof: str, *,
                        aum_usd: float, target_vol: float, max_leverage: float,
                        vol_lookback: int = 20, trend_windows: tuple[int, ...] = (20, 60, 120)) -> dict:
    """Compute capital-targeting changes for specified rules, not an inferred CTA position."""
    if aum_usd <= 0 or target_vol <= 0 or max_leverage <= 0 or vol_lookback < 2:
        raise ValueError("AUM, target volatility and leverage cap must be positive; lookback >= 2")
    if not trend_windows or min(trend_windows) < 2:
        raise ValueError("Trend windows must each be at least two sessions")
    date = pd.Timestamp(asof).normalize()
    p = prices[prices.ticker.eq(ticker.upper()) & prices.date.le(date)].sort_values("date")
    if p.duplicated("date").any():
        raise ValueError("Duplicate ticker dates")
    max_window = max(vol_lookback + 2, max(trend_windows) + 2)
    if len(p) < max_window:
        raise ValueError(f"Need at least {max_window} observed sessions for requested rules")
    if p.date.iloc[-1] != date:
        raise ValueError("No same-date close; refuse stale systematic model")
    if p.close.le(0).any():
        raise ValueError("Prices must be positive")
    px = p.close.to_numpy(dtype=float)
    ret = px[1:] / px[:-1] - 1.0
    # Trailing observed daily volatility, annualized. Zero vol does not authorize unlimited leverage.
    vol_now = float(ret[-vol_lookback:].std(ddof=1) * np.sqrt(252))
    vol_prev = float(ret[-vol_lookback - 1:-1].std(ddof=1) * np.sqrt(252))
    if vol_now <= 0 or vol_prev <= 0:
        raise ValueError("Zero historical volatility: cannot construct a scaled exposure")
    def vol_target(vol: float) -> float:
        return min(max_leverage, target_vol / vol)
    leverage_now = vol_target(vol_now)
    leverage_prev = vol_target(vol_prev)
    day_return = float(ret[-1])
    # Required underlying notional change after yesterday's position has drifted with market prices.
    # Constant reference AUM is an explicit simplification (not realized CTA portfolio accounting).
    rebalance_vol = aum_usd * (leverage_now - leverage_prev * (1 + day_return))
    def trend_score(offset: int) -> float:
        asof_idx = len(px) - 1 - offset
        directions = [np.sign(px[asof_idx] / px[asof_idx - window] - 1)
                      for window in trend_windows]
        return float(np.mean(directions))
    trend_now, trend_prev = trend_score(0), trend_score(1)
    exposure_now = trend_now * leverage_now
    exposure_prev = trend_prev * leverage_prev
    rebalance_cta = aum_usd * (exposure_now - exposure_prev * (1 + day_return))
    return {
        "ticker": ticker.upper(), "asof_close": str(date.date()),
        "input_price": float(px[-1]), "observed_day_return": day_return,
        "observed_annualized_volatility": vol_now,
        "scenario_aum_usd": float(aum_usd),
        "assumed_target_volatility": float(target_vol),
        "assumed_max_leverage": float(max_leverage),
        "volatility_lookback_sessions": vol_lookback,
        "assumed_trend_windows_sessions": list(trend_windows),
        "vol_target_index_equivalent_change_usd": float(rebalance_vol),
        "cta_index_equivalent_change_usd": float(rebalance_cta),
        "cta_trend_score_now": trend_now,
        "cta_trend_score_previous_close": trend_prev,
        "exposure_target_now": exposure_now,
        "exposure_target_previous_close": exposure_prev,
        "warning": "User-specified scenario AUM and parameters, NOT inferred strategy AUM or actual flows. CTA and volatility-targeting outcomes are alternative models; do not sum them unless capital allocations are separately specified.",
    }
