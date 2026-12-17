"""Assemble an ex-post evaluation panel from strictly dated market observations."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .core import Config, create_signal
from .sec_supply import supply_asof


def build_alpha_panel(data: dict[str, pd.DataFrame], start: str, end: str, *,
                      supply: pd.DataFrame | None = None,
                      short_interest: pd.DataFrame | None = None,
                      cfg: Config = Config()) -> tuple[pd.DataFrame, dict]:
    """One-session, delayed-entry panel; requires historical total-return closes.

    Market cap must be a historical snapshot for signal date, not a current
    capitalization backfilled across history. Signal input gates are inherited
    from create_signal, including fund and holding publication availability.
    """
    prices = data["prices"]
    needed = {"date", "ticker", "total_return_close", "market_cap_usd"}
    if not needed.issubset(prices.columns):
        raise ValueError("Need historical market_cap_usd and total_return_close in prices.csv; do not fabricate values")
    if prices.duplicated(["date", "ticker"]).any():
        raise ValueError("Duplicate stock observation")
    tr = prices.pivot(index="date", columns="ticker", values="total_return_close").sort_index()
    cap = prices.pivot(index="date", columns="ticker", values="market_cap_usd").sort_index()
    days = tr.index
    skipped: dict[str, int] = {}
    panels = []
    for i, day in enumerate(days):
        if not pd.Timestamp(start) <= day <= pd.Timestamp(end) or i < 20 or i + 2 >= len(days):
            continue
        try:
            signal, _ = create_signal(data, day, cfg)
            if signal.score.isna().any():
                raise ValueError("Incomplete fund-flow signal coverage")
            tickers = signal.ticker.to_list()
            for field, rowdate, source in (
                ("momentum earlier close", days[i - 20], tr),
                ("momentum current close", day, tr),
                ("total-return entry", days[i + 1], tr),
                ("total-return exit", days[i + 2], tr),
                ("historical market capitalization", day, cap),
            ):
                if not set(tickers).issubset(source.columns):
                    raise ValueError(f"Missing {field} security columns")
                values = source.loc[rowdate, tickers].to_numpy(dtype=float)
                if not np.isfinite(values).all() or (values <= 0).any():
                    raise ValueError(f"Missing or invalid {field}")
            part = signal[["ticker", "sector", "weight", "score", "adv20_usd"]].copy()
            part = part.rename(columns={"weight": "benchmark_weight", "score": "flow_pressure"})
            part["signal_asof"] = day
            part["flow_available_on"] = day
            part["entry_date"] = days[i + 1]
            part["exit_date"] = days[i + 2]
            part["momentum20"] = (tr.loc[day, tickers].to_numpy(dtype=float) /
                                  tr.loc[days[i - 20], tickers].to_numpy(dtype=float) - 1)
            part["market_cap_usd"] = cap.loc[day, tickers].to_numpy(dtype=float)
            part["total_return_entry"] = tr.loc[days[i + 1], tickers].to_numpy(dtype=float)
            part["total_return_exit"] = tr.loc[days[i + 2], tickers].to_numpy(dtype=float)
            if supply is not None:
                known = supply_asof(supply, day).rename(columns={
                    "available_on": "supply_available_on", "issuance_ratio": "issuance_ratio"})
                part = part.merge(known[["ticker", "supply_available_on", "issuance_ratio"]],
                                  on="ticker", how="left", validate="one_to_one")
                if part.issuance_ratio.isna().any():
                    raise ValueError("Incomplete point-in-time share-change proxy")
            if short_interest is not None:
                required = {"ticker", "settlement_date", "available_on", "short_interest_ratio"}
                if not required.issubset(short_interest.columns):
                    raise ValueError("Short interest needs ticker, settlement_date, available_on, short_interest_ratio")
                si = short_interest.copy()
                si["available_on"] = pd.to_datetime(si.available_on).dt.normalize()
                si["settlement_date"] = pd.to_datetime(si.settlement_date).dt.normalize()
                si = si[si.available_on.lt(day) & si.settlement_date.le(day)]
                # Do not confuse short-sale volume with reported open short interest.
                si = (si.sort_values(["ticker", "settlement_date", "available_on"])
                      .groupby("ticker", as_index=False).tail(1))
                si = si[si.available_on.ge(day - pd.Timedelta(days=45))]
                part = part.merge(si[["ticker", "available_on", "short_interest_ratio"]].rename(
                    columns={"available_on": "short_interest_available_on"}),
                    on="ticker", how="left", validate="one_to_one")
                if part.short_interest_ratio.isna().any():
                    raise ValueError("Missing or stale published short-interest positions")
            panels.append(part)
        except (ValueError, KeyError) as error:
            message = str(error)
            skipped[message] = skipped.get(message, 0) + 1
    panel = pd.concat(panels, ignore_index=True) if panels else pd.DataFrame()
    return panel, {
        "status": "ready_for_walkforward_test" if not panel.empty else "NO COMPLETE POINT_IN_TIME_PANEL",
        "complete_signal_sessions": int(panel.signal_asof.nunique()) if not panel.empty else 0,
        "observations": len(panel), "skipped_reasons": skipped,
        "returns": "total_return_close series supplied by a verified source; enter close t+1, exit close t+2",
        "fund_clock": "create_signal's available_on/published_at gates",
        "market_cap_clock": "historical stock market cap must be contemporaneous with signal close",
        "source_note": "Underlying issuer historical holdings and daily flows are not packaged; no live results implied",
    }
