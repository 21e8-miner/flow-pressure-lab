"""Describe passive-pressure/momentum alignment without predicting a crash."""

from __future__ import annotations

import numpy as np
import pandas as pd


def momentum_alignment(signal: pd.DataFrame, prices: pd.DataFrame,
                       asof: str, lookback: int = 20) -> dict:
    date = pd.Timestamp(asof).normalize()
    p = prices[prices.date.le(date)].pivot(index="date", columns="ticker", values="close").sort_index()
    if len(p) < lookback + 1:
        return {"status": "unavailable: insufficient price sessions"}
    names = set(signal.loc[signal.score.notna(), "ticker"]) & set(p.columns)
    if len(names) < 3:
        return {"status": "unavailable: fewer than three names"}
    names = sorted(names)
    current, past = p.loc[p.index[-1], names], p.loc[p.index[-(lookback + 1)], names]
    momenta = current / past - 1
    signal_score = signal.set_index("ticker").loc[names, "score"]
    valid = momenta.notna() & signal_score.notna() & (past > 0) & (current > 0)
    if valid.sum() < 3:
        return {"status": "unavailable: not enough common priced names"}
    rho = signal_score[valid].corr(momenta[valid], method="spearman")
    if not np.isfinite(rho):
        return {"status": "unavailable: no cross-sectional dispersion"}
    return {
        "status": "observed alignment; no forward-return claim",
        "asof": str(date.date()),
        "names": int(valid.sum()),
        "trailing_sessions": lookback,
        "spearman_flow_vs_momentum": float(rho),
        "interpretation": "Positive means the strongest modeled flow names have tended to outperform over the trailing window; negative means they diverge. Neither sign alone predicts a momentum crash.",
    }
