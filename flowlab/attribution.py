"""Attribution of dated observed ETF holdings changes; not a flow forecast."""

from __future__ import annotations

import numpy as np
import pandas as pd


def decompose_holdings_changes(observed: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    required = {"ticker", "date", "net_value_usd", "net_value_beyond_growth_usd"}
    missing = required - set(observed.columns)
    if missing:
        raise ValueError(f"Missing observation fields: {sorted(missing)}")
    if observed.date.nunique() != 1 or observed.ticker.duplicated().any():
        raise ValueError("One observation date and one row per ticker are required")
    s = observed.copy()
    s["growth_component_usd"] = s.net_value_usd - s.net_value_beyond_growth_usd
    s["raw_sign"] = np.sign(s.net_value_usd)
    s["relative_sign"] = np.sign(s.net_value_beyond_growth_usd)
    s["sign_reversal"] = s.raw_sign * s.relative_sign < 0
    s["growth_masked_reduction"] = (s.raw_sign > 0) & (s.relative_sign < 0)
    s["growth_masked_addition"] = (s.raw_sign < 0) & (s.relative_sign > 0)
    s = s.sort_values("net_value_beyond_growth_usd")
    report = {
        "observation_date": str(s.date.iloc[0]),
        "rows": len(s),
        "raw_vs_relative_sign_reversals": int(s.sign_reversal.sum()),
        "raw_increase_relative_decrease_count": int(s.growth_masked_reduction.sum()),
        "raw_decrease_relative_increase_count": int(s.growth_masked_addition.sum()),
        "selected_raw_total_usd": float(s.net_value_usd.sum()),
        "selected_relative_total_usd": float(s.net_value_beyond_growth_usd.sum()),
        "selected_growth_component_usd": float(s.growth_component_usd.sum()),
        "interpretation": "Descriptive arithmetic using selected issuer-derived positions; no causal attribution to ETF cash inflows.",
        "coverage_warning": "Only the user-selected stock extract. Totals are NOT market-wide, and selected names may represent overlapping ETF holdings.",
        "source": "https://tickerinside.com/api/v1/flows.json",
    }
    return s, report
