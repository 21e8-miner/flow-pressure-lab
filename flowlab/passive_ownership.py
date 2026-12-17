"""Publication-aware lower-bound ownership estimates for directly held shares."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class FundPosition:
    fund_id: str
    security_id: str
    shares: float
    holding_date: datetime
    published_at: datetime


@dataclass(frozen=True)
class IssuerShares:
    security_id: str
    shares_outstanding: float
    effective_date: datetime
    published_at: datetime


def observed_direct_ownership(
    holdings: list[FundPosition],
    issuer: IssuerShares,
    as_of: datetime,
    expected_fund_ids: set[str],
) -> dict:
    if not expected_fund_ids:
        raise ValueError("Explicit nonempty fund universe is required")
    if as_of.tzinfo is None or any(
        r.published_at.tzinfo is None or r.holding_date.tzinfo is None for r in holdings
    ) or issuer.published_at.tzinfo is None:
        raise ValueError("All timestamps must include a timezone")
    issuer_available = issuer.published_at <= as_of
    if not issuer_available or issuer.shares_outstanding <= 0:
        raise ValueError("Issuer denominator not available as of requested time")
    by_fund = {}
    for record in holdings:
        if (record.security_id != issuer.security_id or record.published_at > as_of
            or record.holding_date > as_of):
            continue
        if record.shares < 0:
            raise ValueError("Short positions must be modeled separately")
        previous = by_fund.get(record.fund_id)
        if previous is None or (record.holding_date, record.published_at) > (
            previous.holding_date, previous.published_at
        ):
            by_fund[record.fund_id] = record
    if not set(by_fund) <= expected_fund_ids:
        raise ValueError("Unexpected fund: fund-universe membership is undefined")
    return {
        "security_id": issuer.security_id,
        "as_of": as_of.isoformat(),
        "observed_direct_fraction": sum(x.shares for x in by_fund.values()) / issuer.shares_outstanding,
        "observed_funds": sorted(by_fund),
        "expected_funds": sorted(expected_fund_ids),
        "coverage_complete_for_supplied_universe": set(by_fund) == expected_fund_ids,
    }


def comparable_ownership_change(prior: dict, current: dict) -> float:
    if (not prior["coverage_complete_for_supplied_universe"]
        or not current["coverage_complete_for_supplied_universe"]
        or prior["expected_funds"] != current["expected_funds"]
        or prior["security_id"] != current["security_id"]):
        raise ValueError("Cannot compare changes with incomplete or inconsistent coverage")
    return current["observed_direct_fraction"] - prior["observed_direct_fraction"]
