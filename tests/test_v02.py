"""Small deterministic fixtures test safety and arithmetic, not return performance."""

import numpy as np
import pandas as pd
import pytest

from flowlab.attribution import decompose_holdings_changes
from flowlab.core import Config, available_inputs, construct_portfolio
from test_core import fixture_data


def test_growth_adjusted_attribution_is_arithmetic_not_flow_prediction():
    table = pd.DataFrame({"date": ["2026-11-03"] * 3, "ticker": ["A", "B", "C"],
                          "net_value_usd": [100, -200, 0],
                          "net_value_beyond_growth_usd": [-25, -150, 0]})
    out, report = decompose_holdings_changes(table)
    assert report["raw_vs_relative_sign_reversals"] == 1
    assert report["raw_increase_relative_decrease_count"] == 1
    assert out.set_index("ticker").loc["A", "growth_component_usd"] == 125


def test_date_only_publication_is_not_evidence_of_intraday_availability():
    fund = pd.DataFrame({"date": pd.to_datetime(["2026-11-06", "2026-11-07"]),
                         "available_on": ["2026-11-07", "2026-11-07"]})
    visible = available_inputs({"fund_days": fund}, pd.Timestamp("2026-11-07"))["fund_days"]
    assert len(visible) == 0


def test_timezone_aware_publication_timestamps_are_respected():
    fund = pd.DataFrame({"date": pd.to_datetime(["2026-11-06"] * 2),
                         "published_at": ["2026-11-06T20:59:00Z", "2026-11-06T21:01:00Z"]})
    visible = available_inputs({"fund_days": fund}, pd.Timestamp("2026-11-06"))["fund_days"]
    assert len(visible) == 1  # Nov 6 New York is standard time: 16:00 = 21:00 UTC


def test_optimizer_blocks_when_risk_is_unmeasured():
    from flowlab.core import create_signal
    data, dates = fixture_data()
    signal, _ = create_signal(data, dates[-3])
    short = data["prices"][data["prices"].date >= dates[-30]]
    with pytest.raises(ValueError, match="fewer than"):
        construct_portfolio(signal, short, dates[-3])


def test_capacity_limit_bound_is_actually_honored():
    from flowlab.core import create_signal
    data, dates = fixture_data()
    signal, _ = create_signal(data, dates[-3])
    aum = 1e9
    weights, info = construct_portfolio(signal, data["prices"], dates[-3], aum_usd=aum)
    merged = weights.set_index("ticker")
    assert (merged.tilt.abs() * aum <= .01 * merged.adv20_usd + .01).all()
    assert info["assumed_portfolio_aum_usd"] == aum
    assert info["liquidity_capacity_ceiling_usd"] >= aum - 1


def test_participation_rejects_nonpositive_capital():
    from flowlab.core import create_signal
    data, dates = fixture_data()
    signal, _ = create_signal(data, dates[-3])
    with pytest.raises(ValueError, match="AUM"):
        construct_portfolio(signal, data["prices"], dates[-3], aum_usd=0)


def test_signal_does_not_depend_on_future_postclose_disclosures():
    from flowlab.core import create_signal
    data, dates = fixture_data()
    date = dates[-3]
    base, _ = create_signal(data, date)
    future = data["fund_days"].copy()
    future["published_at"] = "2026-07-01T00:00:00Z"
    # All of the supplied history is incorrectly marked as prepublished,
    # except the latest row (which is timestamped after the signal cutoff).
    ix = future.date.eq(date)
    future.loc[ix, "published_at"] = (date + pd.Timedelta(days=1)).strftime("%Y-%m-%dT20:00:00Z")
    data["fund_days"] = future
    again, _ = create_signal(data, date)
    pd.testing.assert_series_equal(base.set_index("ticker").score,
                                   again.set_index("ticker").score)


def test_audit_reports_missing_coverage_not_imputed():
    from flowlab.audit import audit_inputs
    data, dates = fixture_data()
    data["prices"] = data["prices"][data["prices"].ticker != "AAA"]
    result = audit_inputs(data, str(dates[-3].date()))
    assert result["status"] == "blocked"
    assert result["checks"]["benchmark_names_with_valid_pressure"] == 3
    assert result["checks"]["missing_names"] == ["AAA"]


def test_regime_requires_real_cross_section_and_does_not_predict_returns():
    from flowlab.regime import momentum_alignment
    from flowlab.core import create_signal
    data, dates = fixture_data()
    signal, _ = create_signal(data, dates[-3])
    aligned = momentum_alignment(signal, data["prices"], str(dates[-3].date()))
    assert aligned["names"] == 4
    assert -1 <= aligned["spearman_flow_vs_momentum"] <= 1
    assert "return" in aligned["interpretation"] or "crash" in aligned["interpretation"]


def test_systematic_model_does_not_claim_actual_aum_or_trade():
    from flowlab.systematic import systematic_scenario
    data, dates = fixture_data()
    report = systematic_scenario(data["prices"], "AAA", str(dates[-1].date()),
                                 aum_usd=1e6, target_vol=.10, max_leverage=1.0, trend_windows=(20, 40, 60))
    assert report["scenario_aum_usd"] == 1e6
    assert np.isfinite(report["cta_index_equivalent_change_usd"])
    assert "NOT inferred" in report["warning"]


def test_systematic_model_requires_real_same_day_market_record():
    from flowlab.systematic import systematic_scenario
    data, dates = fixture_data()
    with pytest.raises(ValueError, match="same-date"):
        systematic_scenario(data["prices"], "AAA", str((dates[-1] + pd.Timedelta(days=3)).date()),
                            aum_usd=1e6, target_vol=.10, max_leverage=1.0, trend_windows=(20, 40, 60))


def test_proshares_cash_and_derivatives_do_not_get_fictitious_equity_weight():
    from flowlab.vendors import parse_proshares_holdings
    holdings = (b"AS OF 11/03/2026\n"
                b"Fund Ticker,Fund Name,Security Ticker,Market Value\n"
                b"NOBL,Test,AAA,300\nNOBL,Test,BBB,200\n")
    out = parse_proshares_holdings(holdings, "NOBL", total_assets_usd=1000)
    assert out.weight.sum() == pytest.approx(.5)


def test_proshares_rejects_stocks_exceeding_fund_nav_by_large_margin():
    from flowlab.vendors import parse_proshares_holdings
    holdings = (b"AS OF 11/03/2026\n"
                b"Fund Ticker,Fund Name,Security Ticker,Market Value\n"
                b"NOBL,Test,AAA,300\nNOBL,Test,BBB,200\n")
    with pytest.raises(ValueError, match="exceed"):
        parse_proshares_holdings(holdings, "NOBL", total_assets_usd=100)


def test_naive_publication_timestamp_is_rejected():
    frame = pd.DataFrame({"date": pd.to_datetime(["2026-11-06"]),
                          "published_at": ["2026-11-06T15:59:00"]})
    with pytest.raises(ValueError, match="timezone"):
        available_inputs({"fund_days": frame}, pd.Timestamp("2026-11-06"))


def test_mixed_precise_and_missing_publication_dates_are_conservative():
    frame = pd.DataFrame({"date": pd.to_datetime(["2026-11-05", "2026-11-06"]),
                          "published_at": [None, "2026-11-06T21:30:00Z"]})
    available = available_inputs({"fund_days": frame}, pd.Timestamp("2026-11-06"))["fund_days"]
    assert available.date.dt.strftime("%Y-%m-%d").tolist() == ["2026-11-05"]


def test_new_york_dst_cutoff_is_four_local_clock_hours_not_four_utc_hours():
    frame = pd.DataFrame({"date": pd.to_datetime(["2026-03-08", "2026-03-08"]),
                          "published_at": ["2026-03-08T19:59:00Z", "2026-03-08T20:01:00Z"]})
    available = available_inputs({"fund_days": frame}, pd.Timestamp("2026-03-08"))["fund_days"]
    assert len(available) == 1  # DST starts March 8; 16:00 New York = 20:00 UTC


def test_backtest_incomplete_history_does_not_claim_cumulative_alpha():
    from flowlab.backtest import walk_forward
    data, dates = fixture_data()
    data["holdings"]["asof"] = dates[-9]
    data["benchmark"]["asof"] = dates[-9]
    result, summary = walk_forward(data, str(dates[-7].date()), str(dates[-3].date()))
    assert len(result) > 0
    assert len(result) < summary["candidate_sessions"]
    assert summary["cumulative_net_excess"] is None
    assert summary["annualized_information_ratio"] is None
    assert summary["performance_status"].startswith("INCOMPLETE")
