"""Model-family arithmetic tests only; all price fixtures are synthetic."""

import numpy as np
import pandas as pd
import pytest

from flowlab.structural import square_root_pressure, legacy_vol_control, lookthrough_exposure


def observed_fixture():
    dates = pd.bdate_range("2026-01-05", periods=80)
    ret = np.r_[0, np.resize([0.01, -0.006, 0.004, 0.008, -0.003, -0.011], 79)]
    close = 100 * np.cumprod(1 + ret)
    p = pd.DataFrame({"date": dates, "ticker": "AAA", "close": close,
                      "volume": 1_000_000})
    return p, dates[-1]


def test_impact_rejects_unknown_transmission_and_preserves_missing():
    prices, asof = observed_fixture()
    signal = pd.DataFrame({"ticker": ["AAA", "MISSING"],
                           "forecast_demand_usd": [1e6, 2e6]})
    with pytest.raises(ValueError, match="transmission"):
        square_root_pressure(signal, prices, str(asof.date()), transmission_fraction=1.1)
    out = square_root_pressure(signal, prices, str(asof.date()), transmission_fraction=0.8)
    assert pd.isna(out.loc[out.ticker.eq("MISSING"), "pressure_proxy_vol_scaled"]).all()
    assert out.loc[out.ticker.eq("AAA"), "scenario_transmitted_usd"].iloc[0] == 800_000


def test_square_root_impact_has_correct_sign_and_scaling():
    prices, asof = observed_fixture()
    sig = pd.DataFrame({"ticker": ["AAA"], "forecast_demand_usd": [4e6]})
    pos = square_root_pressure(sig, prices, str(asof.date()), transmission_fraction=1.)
    neg = square_root_pressure(sig.assign(forecast_demand_usd=-4e6), prices,
                               str(asof.date()), transmission_fraction=1.)
    quarter = square_root_pressure(sig, prices, str(asof.date()), transmission_fraction=.25)
    a = pos.pressure_proxy_vol_scaled.iloc[0]
    assert a > 0 and neg.pressure_proxy_vol_scaled.iloc[0] == pytest.approx(-a)
    assert quarter.pressure_proxy_vol_scaled.iloc[0] == pytest.approx(a / 2)


def test_impact_no_price_on_requested_date_stays_missing():
    prices, asof = observed_fixture()
    sig = pd.DataFrame({"ticker": ["AAA"], "forecast_demand_usd": [4e6]})
    out = square_root_pressure(sig, prices, str((asof + pd.Timedelta(days=1)).date()),
                               transmission_fraction=1.)
    assert pd.isna(out.pressure_proxy_vol_scaled.iloc[0])


def test_legacy_vol_control_uses_more_conservative_window():
    prices, asof = observed_fixture()
    result = legacy_vol_control(prices, "AAA", str(asof.date()), aum_usd=1e6,
                                target_volatility=.1, leverage_cap=1)
    assert result["binding_window_now"] in ("short", "long")
    assert result["exposure_multiple_after"] <= 1
    assert result["scenario_rebalance_usd"] == pytest.approx(
        result["target_notional_usd"] - result["drifted_prior_notional_usd"])
    assert "Hypothetical" in result["interpretation"]


def test_legacy_vol_control_disallows_stale_close():
    prices, asof = observed_fixture()
    with pytest.raises(ValueError, match="dated prices"):
        legacy_vol_control(prices, "AAA", str((asof + pd.Timedelta(days=5)).date()),
                           aum_usd=1e6, target_volatility=.1, leverage_cap=1)


def test_fund_of_funds_lookthrough_avoids_duplicate_exposure():
    h = pd.DataFrame([
        ["TARGET", "INDEX", "FUND", .70],
        ["TARGET", "BOND", "CASH", .30],
        ["INDEX", "AAA", "STOCK", .60],
        ["INDEX", "BBB", "STOCK", .40],
    ], columns=["fund", "asset_id", "asset_type", "weight"])
    output = lookthrough_exposure(h, "TARGET").set_index("ticker").economic_weight
    assert output.loc["AAA"] == pytest.approx(.42)
    assert output.loc["BBB"] == pytest.approx(.28)
    assert output.sum() == pytest.approx(.7)


def test_fund_lookthrough_flags_missing_children_and_cycles():
    h = pd.DataFrame([["TARGET", "INDEX", "FUND", 1]],
                     columns=["fund", "asset_id", "asset_type", "weight"])
    with pytest.raises(ValueError, match="Missing child"):
        lookthrough_exposure(h, "TARGET")
    h = pd.concat([h, pd.DataFrame([["INDEX", "TARGET", "FUND", 1]], columns=h.columns)])
    with pytest.raises(ValueError, match="Cycle"):
        lookthrough_exposure(h, "TARGET")


def test_overweight_fund_rejected():
    h = pd.DataFrame([["F", "AAA", "STOCK", .8], ["F", "BBB", "STOCK", .4]],
                     columns=["fund", "asset_id", "asset_type", "weight"])
    with pytest.raises(ValueError, match="exceed"):
        lookthrough_exposure(h, "F")
