"""Issuer-derived ProShares NAV history mirror; a fall-back, not the issuer."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from .official_data import download_raw
from .vendors import append_unique

GITHUB_CONTENTS = "https://api.github.com/repos/daggerok/ProShares/contents/api/proshares/funds/{fund}/history"
GITHUB_RAW = "https://raw.githubusercontent.com/daggerok/ProShares/main/api/proshares/funds/{fund}/history/{page}"


def parse_mirror_page(raw: bytes, expected_fund: str) -> tuple[pd.DataFrame, dict]:
    data = json.loads(raw)
    if data.get("ticker") != expected_fund or not isinstance(data.get("rows"), list):
        raise ValueError("Unexpected ProShares mirror JSON or ticker mismatch")
    required = {"Date", "NAV", "Shares Outstanding", "Total Net Assets"}
    if not required.issubset(data.get("headers", [])):
        raise ValueError("Missing issuer-history columns in mirror")
    table = pd.DataFrame(data["rows"])
    if not required.issubset(table.columns):
        raise ValueError("Mirror page lacks required values")
    result = pd.DataFrame({
        "date": pd.to_datetime(table["Date"], format="%b %d %Y", errors="raise").dt.strftime("%Y-%m-%d"),
        "fund": expected_fund,
        "nav": pd.to_numeric(table["NAV"], errors="raise"),
        "shares_outstanding": pd.to_numeric(table["Shares Outstanding"], errors="raise"),
        "aum_reported_usd": pd.to_numeric(table["Total Net Assets"], errors="raise"),
    })
    if not (result.nav.gt(0).all() and result.shares_outstanding.gt(0).all()
            and np.isfinite(result.aum_reported_usd).all()):
        raise ValueError("Nonpositive NAV/shares or nonfinite reported AUM")
    aum_calc = result.nav * result.shares_outstanding
    if not np.allclose(aum_calc, result.aum_reported_usd, rtol=1e-5, atol=1):
        raise ValueError("Fund NAV times reported shares does not match reported net assets")
    if result.date.duplicated().any():
        raise ValueError("Duplicate dates within mirror page")
    return result, {"page": data.get("page"), "total_rows_reported": data.get("totalRows"),
                    "rows": len(result)}


def sync_mirror_fund(fund: str, root: Path) -> dict:
    fund = fund.upper()
    if not re.fullmatch(r"[A-Z]{2,6}", fund):
        raise ValueError("Invalid fund")
    raw_dir = root / "raw" / "proshares_mirror" / fund
    listing_path = raw_dir / "index.json"
    listing_meta = download_raw(GITHUB_CONTENTS.format(fund=fund), listing_path, max_bytes=100_000)
    files = json.loads(listing_path.read_text())
    pages = sorted(x["name"] for x in files if re.fullmatch(r"\d{3}\.json", x.get("name", "")))
    if not pages:
        raise ValueError("No mirror history pages found")
    frames, sources = [], []
    for page in pages:
        path = raw_dir / page
        meta = download_raw(GITHUB_RAW.format(fund=fund, page=page), path, max_bytes=2_000_000)
        frame, details = parse_mirror_page(path.read_bytes(), fund)
        frames.append(frame)
        sources.append({**meta, **details})
    combined = pd.concat(frames, ignore_index=True).sort_values("date")
    if combined.date.duplicated().any():
        raise ValueError("Duplicate dates across pages")
    if len(combined) != sources[0]["total_rows_reported"]:
        raise ValueError("History pages do not sum to reported total")
    # Historical publication timestamps are not supplied by this third-party mirror.
    # Do not manufacture them; the primary signal pipeline remains publication-locked.
    columns = ["date", "fund", "nav", "shares_outstanding"]
    append_unique(root / "fund_days.csv", combined[columns], ["fund", "date"])
    combined.to_csv(raw_dir / "reconstructed_history.csv", index=False)
    report = {"fund": fund, "first_date": combined.date.min(), "last_date": combined.date.max(),
              "rows": len(combined), "listing": listing_meta, "pages": sources,
              "provenance": "Third-party GitHub mirror of ProShares issuer-derived daily history, not an issuer API response",
              "trading_clock": "UNKNOWN: mirror contains no original availability timestamps",
              "meaning": "Share creations and redemptions are observed changes, not underlying-stock executed trades"}
    (raw_dir / "provenance.json").write_text(json.dumps(report, indent=2))
    return report


def evaluate_mirror_creation_forecast(history: pd.DataFrame, start: str, end: str,
                                      span: int = 5) -> pd.DataFrame:
    """Evaluate fixed-rate EWMA against zero; no parameters fitted to test period."""
    if span < 2:
        raise ValueError("EWMA span must be >= 2")
    result = []
    for ticker, source in history.groupby("fund"):
        panel = source.copy().sort_values("date")
        panel = panel.drop_duplicates("date", keep="last")
        panel["creation_rate"] = panel.shares_outstanding.pct_change()
        forecasts = panel.creation_rate.ewm(span=span, adjust=False).mean().shift(1)
        panel["ewma_forecast"] = forecasts
        mask = panel.date.between(start, end) & panel.creation_rate.notna() & panel.ewma_forecast.notna()
        observed = panel[mask]
        if observed.empty:
            continue
        actual = observed.creation_rate.to_numpy(float)
        pred = observed.ewma_forecast.to_numpy(float)
        baseline = np.sqrt(np.mean(actual ** 2))
        ewma = np.sqrt(np.mean((actual - pred) ** 2))
        result.append({"fund": ticker, "from_date": observed.date.min(),
                       "to_date": observed.date.max(), "observations": len(observed),
                       "rmse_zero": baseline, "rmse_ewma": ewma,
                       "rmse_ratio": ewma / baseline if baseline else np.nan,
                       "model": f"EWMA(span={span}), one session lag",
                       "outcome": "EWMA better" if ewma < baseline else "zero better or equal"})
    return pd.DataFrame(result)
