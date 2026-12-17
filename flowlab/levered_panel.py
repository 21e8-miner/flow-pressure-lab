"""Separate observable leveraged-fund share changes from theoretical reset demand."""

import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FundDay:
    ticker: str
    family: str
    leverage: int
    date: str
    nav: float
    shares: float
    aum: float
    source_sha: str


def read_observations(path: Path) -> list[FundDay]:
    with path.open(newline="", encoding="utf-8") as source:
        return [
            FundDay(
                ticker=row["ticker"],
                family=row["family"],
                leverage=int(row["leverage"]),
                date=row["date"],
                nav=float(row["nav"]),
                shares=float(row["shares"]),
                aum=float(row["aum"]),
                source_sha=row["source_sha"],
            )
            for row in csv.DictReader(source)
        ]


def fund_day_components(before: FundDay, after: FundDay, underlying_return: float) -> dict:
    if (before.ticker, before.family, before.leverage) != (
        after.ticker, after.family, after.leverage
    ):
        raise ValueError("Fund identity changed")
    if before.date >= after.date:
        raise ValueError("Daily observations must be consecutive and ordered")
    for day in (before, after):
        if min(day.aum, day.nav, day.shares) <= 0:
            raise ValueError("Invalid fund observation")
        if abs(day.nav * day.shares - day.aum) / day.aum > 0.0001:
            raise ValueError("NAV times shares does not reconcile to fund net assets")
    l = before.leverage
    return {
        "ticker": before.ticker,
        "family": before.family,
        "leverage": l,
        "date": after.date,
        "prior_aum": before.aum,
        "current_aum": after.aum,
        "underlying_return": underlying_return,
        "fund_nav_return": after.nav / before.nav - 1,
        "share_change": after.shares - before.shares,
        "share_change_value_at_current_nav": (after.shares - before.shares) * after.nav,
        "theoretical_reset_index_exposure": l * (l - 1) * before.aum * underlying_return,
        "creation_linked_index_exposure_proxy": l * (after.shares - before.shares) * after.nav,
    }


def index_close_return(previous_close: float, current_close: float) -> float:
    if min(previous_close, current_close) <= 0:
        raise ValueError("Index closes must be positive")
    return current_close / previous_close - 1


def grouped_components(observations: list[FundDay], index_returns: dict[str, float]) -> list[dict]:
    buckets: dict[str, list[FundDay]] = {}
    for record in observations:
        buckets.setdefault(record.ticker, []).append(record)
    output = []
    for ticker, records in sorted(buckets.items()):
        days = sorted(records, key=lambda x: x.date)
        if len(days) != 2:
            raise ValueError(f"Need exactly two daily observations for {ticker}")
        output.append(fund_day_components(days[0], days[1], index_returns[days[0].family]))
    return output


def historical_revision(old_nav: float, old_shares: float, new_nav: float, new_shares: float) -> dict:
    old_assets = old_nav * old_shares
    new_assets = new_nav * new_shares
    if min(old_nav, old_shares, new_nav, new_shares) <= 0:
        raise ValueError("Invalid share or NAV observation")
    return {
        "nav_multiplier": new_nav / old_nav,
        "shares_multiplier": new_shares / old_shares,
        "asset_discrepancy_fraction": (new_assets - old_assets) / old_assets,
        "share_basis_changed": abs(new_nav / old_nav - 1) > 0.001
        and abs((new_nav / old_nav) * (new_shares / old_shares) - 1) < 0.001,
    }
