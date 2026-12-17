"""Synthetic regression fixtures; these never represent empirical market results."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from flowlab.alpha import prepare_alpha_panel, walkforward_alpha_test
from flowlab.sec_supply import parse_sec_companyfacts, supply_asof


def panel_fixture(days=14, names=8):
    dates = pd.bdate_range("2025-01-02", periods=days + 3)
    rows = []
    for i in range(days):
        for j in range(names):
            rows.append({
                "signal_asof": dates[i], "flow_available_on": dates[i],
                "entry_date": dates[i + 1], "exit_date": dates[i + 2],
                "ticker": f"T{j}", "sector": "A" if j % 2 else "B",
                "benchmark_weight": 1 / names, "flow_pressure": (j - names / 2) * .01 + i * .001,
                "momentum20": (j % 3 - 1) * .01,
                "market_cap_usd": 1e9 * (j + 1), "adv20_usd": 1e6 * (j + 1),
                "total_return_entry": 100.0,
                "total_return_exit": 100 * (1 + .001 * j - .0002 * i),
            })
    return pd.DataFrame(rows)


def test_alpha_requires_actual_clock_and_total_return_fields():
    p = panel_fixture()
    assert len(prepare_alpha_panel(p, min_names=8)) == len(p)
    with pytest.raises(ValueError, match="flow_available_on"):
        prepare_alpha_panel(p.drop(columns="flow_available_on"), min_names=8)
    p.loc[0, "flow_available_on"] = pd.Timestamp("2026-01-01")
    with pytest.raises(ValueError, match="Future"):
        prepare_alpha_panel(p, min_names=8)


def test_alpha_requires_complete_cross_section_and_adjusted_prices():
    p = panel_fixture()
    with pytest.raises(ValueError, match="benchmark weight coverage"):
        prepare_alpha_panel(p.drop(index=0), min_names=7)
    with pytest.raises(ValueError, match="total_return_entry"):
        prepare_alpha_panel(p.drop(columns="total_return_entry"), min_names=8)
    with pytest.raises(ValueError, match="Duplicate"):
        prepare_alpha_panel(pd.concat([p, p.head(1)]), min_names=8)


def test_alpha_walkforward_respects_label_exit_and_embargo():
    p = panel_fixture(days=16, names=8)
    rows, report = walkforward_alpha_test(p, min_train_days=5, min_names=8,
                                          embargo_sessions=2, rolling_train_days=7)
    assert not rows.empty
    assert (rows.latest_training_exit < rows.signal_asof).all()
    assert rows.n_training_dates.max() <= 7
    assert report["status"] == "out_of_sample_predictions"
    assert report["out_of_sample_days"] > 0
    assert "flow_pressure" in report["flow_features"]


def test_alpha_optional_supply_and_short_interest_are_explicit():
    p = panel_fixture()
    with pytest.raises(ValueError, match="Supply interaction requested"):
        walkforward_alpha_test(p, min_train_days=5, min_names=8, require_supply=True)
    p["issuance_ratio"] = .01
    with pytest.raises(ValueError, match="supply_available_on"):
        walkforward_alpha_test(p, min_train_days=5, min_names=8, require_supply=True)
    p["supply_available_on"] = p.signal_asof
    p["short_interest_ratio"] = .1
    p["short_interest_available_on"] = p.signal_asof
    rows, report = walkforward_alpha_test(p, min_train_days=5, min_names=8,
                                          require_supply=True, require_short_interest=True,
                                          momentum_interaction=True)
    assert not rows.empty
    assert "flow_x_issuance" in report["flow_features"]
    assert "flow_x_short_interest" in report["flow_features"]
    assert "flow_x_momentum" in report["flow_features"]
    assert "flow_pressure" in report["flow_features"]
    assert "sector fixed effects" in report["controls"]


def test_alpha_insufficient_history_has_no_fake_alpha():
    p = panel_fixture(days=7)
    rows, report = walkforward_alpha_test(p, min_train_days=7, min_names=8)
    assert rows.empty
    assert report["status"] == "INSUFFICIENT VERIFIED HISTORY"
    assert "incremental_rank_ic" not in report


def test_alpha_has_no_training_target_leakage(monkeypatch):
    p = panel_fixture(days=16)
    a, _ = walkforward_alpha_test(p, min_train_days=5, min_names=8)
    first = a.signal_asof.min()
    modified = p.copy()
    modified.loc[modified.signal_asof >= first, "total_return_exit"] *= 1.5
    b, _ = walkforward_alpha_test(modified, min_train_days=5, min_names=8)
    a0 = a[a.signal_asof.eq(first)].pred_with_flow.to_numpy()
    b0 = b[b.signal_asof.eq(first)].pred_with_flow.to_numpy()
    np.testing.assert_allclose(a0, b0)


def test_sec_shares_uses_reported_filing_clock_and_no_sbc_invention():
    payload = {"cik": 12345, "facts": {"dei": {"EntityCommonStockSharesOutstanding": {
        "units": {"shares": [
            {"end": "2024-12-31", "filed": "2025-02-01", "val": 100000,
             "form": "10-K", "accn": "000-1"},
            {"end": "2025-03-31", "filed": "2025-05-01", "val": 100500,
             "form": "10-Q", "accn": "000-2"},
            {"end": "2025-03-31", "filed": "2025-06-01", "val": 101000,
             "form": "10-Q/A", "accn": "000-3"},
        ]}}}}}
    rows = parse_sec_companyfacts(payload, "TEST")
    assert len(rows) == 2
    assert rows.iloc[-1].net_share_change_ratio == pytest.approx(.005)
    assert rows.iloc[-1].filed_on == pd.Timestamp("2025-05-01")
    assert supply_asof(rows, "2025-05-01").empty is False
    assert supply_asof(rows, "2025-05-02").iloc[0].issuance_ratio == pytest.approx(.005)
    assert supply_asof(rows, "2025-05-03").iloc[0].issuance_ratio == pytest.approx(.005)


def test_sec_possible_split_is_flagged_not_misread_as_issuance():
    payload = {"cik": 123, "facts": {"dei": {"EntityCommonStockSharesOutstanding": {
        "units": {"shares": [
            {"end": "2024-12-31", "filed": "2025-01-11", "val": 1000, "form": "10-K", "accn": "a"},
            {"end": "2025-03-31", "filed": "2025-05-11", "val": 3000, "form": "10-Q", "accn": "b"}
        ]}}}}}
    s = parse_sec_companyfacts(payload, "TEST")
    assert bool(s.iloc[-1].possible_split_or_major_event)
    assert np.isnan(supply_asof(s, "2025-05-14").iloc[0].issuance_ratio)


def _builder_data():
    dates = pd.bdate_range("2025-01-02", periods=38)
    tickers = ["AAA", "BBB", "CCC", "DDD"]
    fund = pd.DataFrame([{"date": d, "fund": "TEST", "nav": 100 + i / 10,
                          "shares_outstanding": 100000 + 100 * i + (i % 3) * 200}
                         for i, d in enumerate(dates)])
    holdings, benchmark, prices = [], [], []
    for i, day in enumerate(dates):
        for j, stock in enumerate(tickers):
            holdings.append({"asof": day, "fund": "TEST", "ticker": stock, "weight": .25})
            benchmark.append({"asof": day, "ticker": stock, "weight": .25,
                              "sector": "A" if j < 2 else "B"})
            prices.append({"date": day, "ticker": stock, "close": 50 + i + j,
                           "total_return_close": 50 + i + j,
                           "volume": 100000, "market_cap_usd": 1e9 * (j + 1)})
    return {"fund_days": fund, "holdings": pd.DataFrame(holdings),
            "benchmark": pd.DataFrame(benchmark), "prices": pd.DataFrame(prices)}


def test_build_alpha_panel_requires_real_total_return_and_cap():
    from flowlab.panel import build_alpha_panel
    data = _builder_data()
    p, report = build_alpha_panel(data, "2025-01-20", "2025-02-24")
    assert report["status"] == "ready_for_walkforward_test"
    assert not p.empty
    assert p.groupby("signal_asof").size().eq(4).all()
    assert (p.entry_date > p.signal_asof).all()
    assert (p.exit_date > p.entry_date).all()
    assert p.flow_available_on.equals(p.signal_asof)
    data["prices"] = data["prices"].drop(columns="total_return_close")
    with pytest.raises(ValueError, match="total_return_close"):
        build_alpha_panel(data, "2025-01-20", "2025-02-24")


def test_builder_does_not_impute_missing_market_cap():
    from flowlab.panel import build_alpha_panel
    data = _builder_data()
    target = pd.Timestamp("2025-02-05")
    data["prices"].loc[data["prices"].date.eq(target) & data["prices"].ticker.eq("AAA"),
                       "market_cap_usd"] = np.nan
    p, report = build_alpha_panel(data, "2025-01-20", "2025-02-24")
    assert target not in set(p.signal_asof)
    assert any("historical market capitalization" in k for k in report["skipped_reasons"])


def test_expected_return_optimizer_uses_risk_and_transaction_cost():
    from flowlab.return_optimizer import optimize_expected_alpha
    dates = pd.bdate_range("2025-01-01", periods=130)
    ticks = ["A", "B", "C", "D"]
    history = pd.DataFrame([{"date": day, "ticker": ticker,
                             "total_return_close": (100 + i * (1+j*.01) +
                                  .1*np.sin(i * (.3 + j*.2)))}
                            for i, day in enumerate(dates) for j, ticker in enumerate(ticks)])
    preds = pd.DataFrame({"ticker": ticks, "sector": ["A", "A", "B", "B"],
                          "benchmark_weight": [.25]*4,
                          "pred_with_flow": [.003, -.003, .003, -.003],
                          "adv20_usd": [1e8]*4})
    weights, diag = optimize_expected_alpha(preds, history, str(dates[-1].date()),
                                            one_way_cost_bps=5, risk_sessions=100)
    assert diag["expected_gross_active_return_fraction"] >= 0
    assert diag["ex_ante_tracking_error"] <= .01001
    assert abs(weights.tilt.sum()) < 1e-6
    assert diag["assumed_one_way_trading_cost_fraction"] >= 0
    assert weights.set_index("ticker").loc["A", "tilt"] > 0


def test_expected_return_optimizer_refuses_missing_total_return_risk():
    from flowlab.return_optimizer import optimize_expected_alpha
    preds = pd.DataFrame({"ticker": ["A", "B"], "sector": ["A", "A"],
                          "benchmark_weight": [.5, .5], "pred_with_flow": [.01, -.01],
                          "adv20_usd": [1e7, 1e7]})
    history = pd.DataFrame({"date": ["2025-01-01", "2025-01-01"],
                            "ticker": ["A", "B"], "close": [5, 10]})
    with pytest.raises(ValueError, match="total_return_close"):
        optimize_expected_alpha(preds, history, "2025-02-01")


def test_corporate_action_string_false_does_not_void_real_creations():
    from flowlab.core import observed_fund_flows
    d = pd.DataFrame({"date": pd.bdate_range("2025-01-01", periods=4),
                      "fund": ["X"]*4, "nav": [100]*4,
                      "shares_outstanding": [1000, 1001, 1002, 1003],
                      "corporate_action": ["no", "false", "YES", "0"]})
    flows = observed_fund_flows(d)
    assert flows.iloc[1].net_created_shares == 1
    assert np.isnan(flows.iloc[2].net_created_shares)
    assert flows.iloc[3].net_created_shares == 1
    d.loc[1, "corporate_action"] = "maybe"
    with pytest.raises(ValueError, match="Invalid corporate_action"):
        observed_fund_flows(d)


def test_portfolio_optimizer_does_not_force_a_trade_from_zero_alpha():
    from flowlab.return_optimizer import optimize_expected_alpha
    dates = pd.bdate_range("2025-01-01", periods=101)
    price = pd.DataFrame([{"date": d, "ticker": stock,
                           "total_return_close": 100 + i + np.sin(i*.21 + j)}
                          for i, d in enumerate(dates) for j, stock in enumerate(["A", "B"])])
    preds = pd.DataFrame({"ticker": ["A", "B"], "sector": ["A", "A"],
                          "benchmark_weight": [.5, .5], "pred_with_flow": [0, 0],
                          "adv20_usd": [1e8, 1e8]})
    weights, info = optimize_expected_alpha(preds, price, str(dates[-1].date()), risk_sessions=90)
    assert np.max(np.abs(weights.tilt)) < 1e-7
    assert abs(info["expected_active_return_less_assumed_cost_fraction"]) < 1e-7
