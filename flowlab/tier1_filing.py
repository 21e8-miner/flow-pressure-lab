"""Reported Tier1 product constraints from the November 20, 2026 Form 485APOS."""

from dataclasses import dataclass
from datetime import date


FILING_URL = (
    "https://www.sec.gov/Archives/edgar/data/890540/"
    "000139834426020391/fp0101806-1_485apos.htm"
)
FILING_DATE = date(2026, 11, 20)
TRUST_CIK = "0000890540"


@dataclass(frozen=True)
class Product:
    ticker: str
    description: str
    tracking_error_low: float | None
    tracking_error_high: float | None
    equity_min: float | None
    equity_max: float | None
    futures_notional_min: float | None
    futures_notional_max: float | None
    subadvisers: tuple[str, ...]


BOGL = Product(
    ticker="BOGL",
    description="Passive-Aware US Large Cap Equities",
    tracking_error_low=0.01,
    tracking_error_high=0.015,
    equity_min=None,
    equity_max=None,
    futures_notional_min=None,
    futures_notional_max=None,
    subadvisers=("Vident Investment Advisory, LLC",),
)

BGLH = Product(
    ticker="BGLH",
    description="Dynamic Allocation US Equities & Managed Futures",
    tracking_error_low=None,
    tracking_error_high=None,
    equity_min=0.25,
    equity_max=0.70,
    futures_notional_min=0.30,
    futures_notional_max=0.75,
    subadvisers=("Vident Investment Advisory, LLC", "Altis Partners (Jersey) Limited"),
)


def effective_equity_exposure(stock_weight: float, index_futures_notional: float) -> float:
    """A beta-one approximation, distinct from managed-futures gross notional."""
    return stock_weight + index_futures_notional
