"""SEC-filed net-share-change proxy. Not daily shares sold or stock-comp sales."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from .vendors import USER_AGENT

SEC_TAGS = (("dei", "EntityCommonStockSharesOutstanding"),
            ("us-gaap", "CommonStockSharesOutstanding"))


def parse_sec_companyfacts(payload: dict, ticker: str) -> pd.DataFrame:
    """Keep originally reported share-count observations and filing dates.

    No fact becomes usable before the following calendar day, since CompanyFacts
    includes a filing DATE but not the EDGAR dissemination time.
    """
    if not isinstance(payload, dict) or not payload.get("cik"):
        raise ValueError("Expected SEC CompanyFacts JSON with CIK")
    facts = payload.get("facts", {})
    rows = []
    for taxonomy, tag in SEC_TAGS:
        for fact in facts.get(taxonomy, {}).get(tag, {}).get("units", {}).get("shares", []):
            if fact.get("form") not in {"10-K", "10-Q", "10-K/A", "10-Q/A"}:
                continue
            if not {"end", "filed", "val", "accn"}.issubset(fact):
                continue
            if "start" in fact:  # Outstanding shares is an instant, not a duration.
                continue
            value = float(fact["val"])
            if not np.isfinite(value) or value <= 0:
                continue
            rows.append({"ticker": ticker.upper(), "cik": int(payload["cik"]),
                         "period_end": fact["end"], "filed_on": fact["filed"],
                         "shares_outstanding": value, "form": fact["form"],
                         "accession": fact["accn"], "taxonomy": taxonomy, "tag": tag})
    if not rows:
        raise ValueError("No supported 10-K/10-Q common-share-count facts; share structure may be unsupported")
    frame = pd.DataFrame(rows)
    for field in ("period_end", "filed_on"):
        frame[field] = pd.to_datetime(frame[field]).dt.normalize()
    # Prefer SEC DEI over US GAAP when both are provided, with an original filing
    # preferred to an amendment. Avoid treating later restatements as historical facts.
    frame["priority"] = frame.taxonomy.map({"dei": 0, "us-gaap": 1})
    frame = (frame.sort_values(["period_end", "priority", "filed_on", "accession"])
             .drop_duplicates("period_end", keep="first")
             .drop(columns="priority").sort_values("period_end"))
    frame["available_on"] = frame.filed_on + pd.Timedelta(days=1)
    frame["prior_shares"] = frame.shares_outstanding.shift(1)
    frame["prior_period_end"] = frame.period_end.shift(1)
    frame["net_share_change_ratio"] = frame.shares_outstanding / frame.prior_shares - 1
    frame["elapsed_report_days"] = (frame.period_end - frame.prior_period_end).dt.days
    # A split/merger can masquerade as issuance; keep the fact and flag the proxy.
    frame["possible_split_or_major_event"] = frame.net_share_change_ratio.abs().gt(.2)
    return frame.reset_index(drop=True)


def supply_asof(snapshots: pd.DataFrame, asof: str | pd.Timestamp) -> pd.DataFrame:
    """Latest disclosed net-share-change ratio known by a signal date, per ticker."""
    day = pd.Timestamp(asof).normalize()
    valid = snapshots[pd.to_datetime(snapshots.available_on).le(day)].copy()
    if valid.empty:
        return pd.DataFrame(columns=["ticker", "period_end", "available_on", "issuance_ratio"])
    selected = valid.sort_values(["ticker", "period_end"]).groupby("ticker", as_index=False).tail(1)
    selected["issuance_ratio"] = selected.net_share_change_ratio.where(~selected.possible_split_or_major_event)
    return selected[["ticker", "period_end", "available_on", "issuance_ratio"]].reset_index(drop=True)


def load_or_fetch_companyfacts(ticker: str, *, cik: int | None = None,
                                source_json: str | Path | None = None) -> tuple[pd.DataFrame, dict]:
    """Fetch real SEC facts using the required HTTP identity, or read supplied JSON."""
    if source_json is not None:
        path = Path(source_json)
        raw = path.read_bytes()
        provenance = {"source": str(path), "mode": "local_file"}
    else:
        if cik is None or cik <= 0:
            raise ValueError("An official CIK is required for live SEC requests")
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
        req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        with urlopen(req, timeout=35) as response:
            raw = response.read()
        provenance = {"source": url, "mode": "SEC_LIVE"}
    facts = json.loads(raw)
    result = parse_sec_companyfacts(facts, ticker)
    if cik is not None and int(facts["cik"]) != cik:
        raise ValueError("CIK mismatch between request and SEC payload")
    provenance.update({"ticker": ticker.upper(), "cik": facts["cik"],
                       "rows": len(result),
                       "meaning": "Filed common-shares-outstanding changes, not primary issuance or sold SBC shares"})
    return result, provenance
