"""Net security exposures implied by hypothetical transfers between funds."""

from __future__ import annotations

import pandas as pd


WEIGHT_COLUMNS = {"event_id", "fund", "ticker", "weight", "asof", "source_url"}
EVENT_COLUMNS = {"event_id", "from_fund", "to_fund", "transfer_usd"}


def rotation_exposure(weights: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """Calculate exposure deltas; neither orders nor estimated market impact."""
    if WEIGHT_COLUMNS.difference(weights.columns) or EVENT_COLUMNS.difference(events.columns):
        raise ValueError("Missing rotation inputs. See examples/rotation_*.csv")
    if weights.duplicated(["event_id", "fund", "ticker"]).any():
        raise ValueError("Duplicate fund/security weights within one event")
    if events.event_id.duplicated().any():
        raise ValueError("Event IDs must be unique")

    w = weights.copy()
    w["weight"] = pd.to_numeric(w.weight, errors="raise")
    if w.weight.isna().any() or not w.weight.between(0, 1).all():
        raise ValueError("Holding weights must be between zero and one")
    e = events.copy()
    e["transfer_usd"] = pd.to_numeric(e.transfer_usd, errors="raise")
    if e.transfer_usd.isna().any() or (e.transfer_usd <= 0).any() or e.from_fund.eq(e.to_fund).any():
        raise ValueError("Transfers must be positive, between different funds")
    if w[["asof", "source_url"]].isna().any().any():
        raise ValueError("Each observed weight needs an as-of date and source")
    out = []
    for event in e.itertuples(index=False):
        subset = w[w.event_id.eq(event.event_id)]
        source = subset[subset.fund.eq(event.from_fund)].set_index("ticker")
        target = subset[subset.fund.eq(event.to_fund)].set_index("ticker")
        if source.empty or target.empty or set(source.index) != set(target.index):
            raise ValueError(f"Event {event.event_id} needs both fund weights for exactly the same named stocks")
        if len(set(subset["asof"])) != 1:
            raise ValueError(f"Event {event.event_id} must use one dated holdings snapshot")
        base = source[["weight"]].rename(columns={"weight": "from_weight"}).join(
            target[["weight"]].rename(columns={"weight": "to_weight"})
        )
        base["delta_weight"] = base.to_weight - base.from_weight
        base["exposure_delta_usd"] = base.delta_weight * float(event.transfer_usd)
        base["event_id"] = event.event_id
        base["from_fund"] = event.from_fund
        base["to_fund"] = event.to_fund
        base["transfer_usd"] = float(event.transfer_usd)
        base["snapshot_asof"] = subset["asof"].iloc[0]
        base["research_only"] = True
        out.append(base.reset_index())
    if not out:
        raise ValueError("At least one rotation event is required")
    return pd.concat(out, ignore_index=True)[[
        "event_id", "snapshot_asof", "from_fund", "to_fund", "ticker",
        "transfer_usd", "from_weight", "to_weight", "delta_weight",
        "exposure_delta_usd", "research_only",
    ]]
