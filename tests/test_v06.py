from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest

from flowlab.levered_panel import (
    FundDay,
    fund_day_components,
    grouped_components,
    historical_revision,
    index_close_return,
    read_observations,
)
from flowlab.passive_ownership import (
    FundPosition,
    IssuerShares,
    comparable_ownership_change,
    observed_direct_ownership,
)
from flowlab.tier1_filing import BGLH, BOGL, effective_equity_exposure
from flowlab.tier1_report import run


DATA = Path(__file__).resolve().parents[1] / "data"


def test_report_real_input(tmp_path):
    result = run(DATA, tmp_path)
    assert (tmp_path / "v06_tier1_filing_flow.html").exists()
    assert (tmp_path / "v06_levered_oct30_components.csv").exists()
    assert result["index_returns"]["NDX"] < -0.03
    assert result["grouped"]["NDX"]["theoretical_reset_index_exposure"] < 0
    assert result["qid_revision"]["share_basis_changed"]


def test_fund_aum_reconciliation_real_observations():
    rows = read_observations(DATA / "proshares_mirror_oct29_oct30_2026.csv")
    assert len(rows) == 16
    for x in rows:
        assert abs(x.aum - x.nav * x.shares) / x.aum < 0.0001
    values = grouped_components(rows, {"SPX": -0.018, "NDX": -0.034})
    assert len(values) == 8


def test_reset_formula_and_creations():
    a = FundDay("TEST", "SPX", 3, "2026-10-29", 10, 100, 1000, "a")
    b = FundDay("TEST", "SPX", 3, "2026-10-30", 9, 110, 990, "a")
    result = fund_day_components(a, b, -0.05)
    assert result["theoretical_reset_index_exposure"] == pytest.approx(-300)
    assert result["creation_linked_index_exposure_proxy"] == pytest.approx(270)


def test_inverse_rebalance_sells_into_negative_index_return():
    a = FundDay("TEST", "SPX", -3, "2026-10-29", 10, 100, 1000, "a")
    b = FundDay("TEST", "SPX", -3, "2026-10-30", 11, 100, 1100, "a")
    assert fund_day_components(a, b, -0.05)["theoretical_reset_index_exposure"] == pytest.approx(-600)


def test_invalid_aum_rejected():
    a = FundDay("T", "SPX", 3, "2026-10-29", 10, 100, 1100, "x")
    b = FundDay("T", "SPX", 3, "2026-10-30", 9, 100, 900, "x")
    with pytest.raises(ValueError, match="reconcile"):
        fund_day_components(a, b, -0.05)


def test_revision_detects_qid_split():
    result = historical_revision(15.0906, 20298900, 60.3624, 5074730)
    assert result["nav_multiplier"] == pytest.approx(4)
    assert result["shares_multiplier"] == pytest.approx(0.25)
    assert result["asset_discrepancy_fraction"] == pytest.approx(0, abs=1e-5)
    assert result["share_basis_changed"]
    assert not historical_revision(1, 100, 1, 100)["share_basis_changed"]


def test_filing_exposure_denominators():
    assert BOGL.tracking_error_low == 0.01
    assert BGLH.futures_notional_max == 0.75
    assert effective_equity_exposure(0.5, -0.15) == pytest.approx(0.35)
    assert effective_equity_exposure(0.5, 0.4) == pytest.approx(0.9)


def test_observed_ownership_uses_publication_timestamp():
    now = datetime(2026, 11, 20, 16, tzinfo=timezone.utc)
    old = now - timedelta(days=30)
    issuer = IssuerShares("ID", 1000, old, old)
    holdings = [
        FundPosition("F1", "ID", 100, old, old),
        FundPosition("F2", "ID", 50, old, now + timedelta(days=1)),
    ]
    data = observed_direct_ownership(holdings, issuer, now, {"F1", "F2"})
    assert data["observed_direct_fraction"] == pytest.approx(0.1)
    assert not data["coverage_complete_for_supplied_universe"]
    with pytest.raises(ValueError, match="incomplete"):
        comparable_ownership_change(data, data)


def test_observed_ownership_change_same_coverage():
    now = datetime(2026, 11, 20, tzinfo=timezone.utc)
    issuer = IssuerShares("ID", 1000, now, now)
    x = observed_direct_ownership(
        [FundPosition("F1", "ID", 200, now, now)], issuer, now, {"F1"}
    )
    y = observed_direct_ownership(
        [FundPosition("F1", "ID", 250, now, now)], issuer, now, {"F1"}
    )
    assert comparable_ownership_change(x, y) == pytest.approx(0.05)


def test_point_in_time_issuer_denominator_gate():
    now = datetime(2026, 11, 20, tzinfo=timezone.utc)
    issuer = IssuerShares("ID", 100, now, now + timedelta(days=1))
    with pytest.raises(ValueError, match="not available"):
        observed_direct_ownership([], issuer, now, {"F1"})


def test_index_close_return_checks():
    assert index_close_return(100, 90) == pytest.approx(-0.1)
    with pytest.raises(ValueError):
        index_close_return(0, 1)


def test_multiseries_trust_filing_filter():
    from flowlab.tier1_watch import recent_trust_filings

    fixture = {"filings": {"recent": {
        "form": ["8-K", "485APOS", "497"],
        "filingDate": ["2026-11-18", "2026-11-20", "2026-11-20"],
        "accessionNumber": ["123", "0001398344-26-020391", "456"],
        "primaryDocument": ["a.htm", "fp0101806-1_485apos.htm", "b.htm"],
    }}}
    rows = recent_trust_filings(fixture)
    assert len(rows) == 2
    assert rows[0]["document"] == "fp0101806-1_485apos.htm"


def test_ownership_without_declared_fund_universe_rejected():
    now = datetime(2026, 11, 20, tzinfo=timezone.utc)
    issuer = IssuerShares("ID", 100, now, now)
    with pytest.raises(ValueError, match="nonempty"):
        observed_direct_ownership([], issuer, now, set())
