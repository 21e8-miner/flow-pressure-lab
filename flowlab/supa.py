"""Live-only performance comparison for the published SUPA500 index."""

from __future__ import annotations

import numpy as np
import pandas as pd


INDEX = {
    "name": "Solactive Tier1 US Large Cap Passive Aware Index NTR",
    "isin": "DE000SL0WXW4",
    "ric": ".SUPA500N",
    "live_start": "2026-12-02",
    "url": "https://www.solactive.com/index/DE000SL0WXW4/",
}


def compare_live_ntr(index_levels: pd.DataFrame, benchmark_levels: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Compare two genuine NTR level series over the live-only intersection."""
    columns = {"date", "ntr_level"}
    if columns.difference(index_levels.columns) or columns.difference(benchmark_levels.columns):
        raise ValueError("Both files need date,ntr_level; use comparable net-total-return benchmarks")

    def standardize(frame: pd.DataFrame, label: str) -> pd.DataFrame:
        x = frame[["date", "ntr_level"]].copy()
        x.date = pd.to_datetime(x.date, errors="raise")
        x.ntr_level = pd.to_numeric(x.ntr_level, errors="raise")
        if x.date.duplicated().any() or x.ntr_level.isna().any() or (x.ntr_level <= 0).any():
            raise ValueError(f"{label}: dates must be unique and NTR levels positive")
        return x.rename(columns={"ntr_level": label}).sort_values("date")

    a = standardize(index_levels, "index_ntr")
    b = standardize(benchmark_levels, "benchmark_ntr")
    live = pd.Timestamp(INDEX["live_start"])
    if set(a.loc[a.date.ge(live), "date"]) != set(b.loc[b.date.ge(live), "date"]):
        raise ValueError("Live index and benchmark calendars do not match; no missing days are imputed")
    aligned = a.merge(b, on="date", validate="one_to_one")
    aligned = aligned[aligned.date.ge(pd.Timestamp(INDEX["live_start"]))].copy()
    if len(aligned) < 2:
        raise ValueError("Need at least two overlapping live observation dates from Dec 2, 2026 onward")
    if (aligned.date.diff().dropna().dt.days > 4).any():
        raise ValueError("Missing trading sessions or a gap longer than a normal holiday weekend")
    for c in ("index_ntr", "benchmark_ntr"):
        aligned[c + "_return"] = aligned[c].pct_change()
    aligned["active_return"] = aligned.index_ntr_return - aligned.benchmark_ntr_return
    active = aligned.active_return.dropna()
    relative = ((aligned.index_ntr.iloc[-1] / aligned.index_ntr.iloc[0]) /
                (aligned.benchmark_ntr.iloc[-1] / aligned.benchmark_ntr.iloc[0]) - 1)
    summary = {
        "index": INDEX,
        "first_date": str(aligned.date.iloc[0].date()),
        "last_date": str(aligned.date.iloc[-1].date()),
        "return_pairs": len(active),
        "relative_compound_return": float(relative),
        "annualized_tracking_error": float(active.std(ddof=1) * np.sqrt(252)) if len(active) >= 20 else None,
        "warning": "Live-only comparison. No attribution, investable ETF return, or alpha causality inferred.",
    }
    aligned.date = aligned.date.dt.strftime("%Y-%m-%d")
    return aligned, summary
