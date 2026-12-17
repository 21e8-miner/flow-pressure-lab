"""Retrospective association test; not a live or point-in-time trading backtest."""

import json
from pathlib import Path

import pandas as pd
from scipy.stats import pearsonr


def summarize_proxy(path: Path, output_directory: Path) -> dict:
    panel = pd.read_csv(path).sort_values("date").reset_index(drop=True)
    if not panel["date"].is_unique:
        raise ValueError("Duplicate dates")
    if len(panel) < 12:
        raise ValueError("Insufficient observations")
    output_directory.mkdir(parents=True, exist_ok=True)
    summary = {}
    for family in ("SPX", "NDX"):
        x = (panel[f"{family}_reset_bn"] + panel[f"{family}_creation_bn"]).iloc[:-1].to_numpy()
        y = panel[f"{family}_r"].iloc[1:].to_numpy()
        if not pd.notna(x).all() or not pd.notna(y).all():
            raise ValueError("Do not impute missing historical observations")
        coefficient, pvalue = pearsonr(x, y)
        sample = pd.DataFrame({"signal": x, "next_return": y})
        decile = max(1, len(sample) // 10)
        sort_by_signal = sample.sort_values("signal")
        low = sort_by_signal.head(decile)["next_return"].mean()
        high = sort_by_signal.tail(decile)["next_return"].mean()
        summary[family] = {
            "observation_days": len(panel),
            "lagged_pairs": len(sample),
            "lagged_correlation": float(coefficient),
            "naive_pvalue_independent_sessions": float(pvalue),
            "tail_sample_size": decile,
            "low_flow_tail_next_return_mean": float(low),
            "high_flow_tail_next_return_mean": float(high),
            "high_minus_low_tail_difference": float(high - low),
        }
        panel[f"{family}_exposure_proxy_bn"] = panel[f"{family}_reset_bn"] + panel[f"{family}_creation_bn"]
        panel[f"{family}_next_day_return"] = panel[f"{family}_r"].shift(-1)
    panel.to_csv(output_directory / "v06_proxy_lagged_panel.csv", index=False)
    payload = {
        "method": "Each day's mirrored NAV-based implied index return is the median of the four leverage-adjusted fund NAV returns. Index-equivalent resetting and share-change proxy derived from four selected funds per family. The predictor is end-of-day reconstructed and aligned with the following fund-implied index return.",
        "validity": "Descriptive retrospective test. No fund shares-availability timestamps, no intraday trading records, and no independently sourced historical index total-return series. Mirror data are mutable and retrospectively adjusted for splits. Zero evidence of investable alpha in this test.",
        "period": [panel['date'].iloc[0], panel['date'].iloc[-1]],
        "families": summary,
    }
    (output_directory / "v06_proxy_test_summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
