from pathlib import Path

import pandas as pd
import pytest

from flowlab.rotation import rotation_exposure

ROOT = Path(__file__).resolve().parents[1]


def inputs():
    return (
        pd.read_csv(ROOT / "examples/rotation_weights_2026-12-16.csv"),
        pd.read_csv(ROOT / "examples/rotation_events_hypothetical.csv"),
    )


def test_rotation_netting_from_real_weights():
    w, e = inputs()
    x = rotation_exposure(w, e).set_index(["event_id", "ticker"])
    assert x.loc[("walmart_staples", "WMT"), "exposure_delta_usd"] == pytest.approx(5095)
    assert x.loc[("semi_rotation", "NVDA"), "exposure_delta_usd"] == pytest.approx(445)
    assert x.loc[("semi_rotation", "MU"), "exposure_delta_usd"] == pytest.approx(3275)
    assert x.research_only.all()


def test_rotation_rejects_unverified_missing_leg():
    w, e = inputs()
    w = w[~w.fund.eq("XLP")]
    with pytest.raises(ValueError, match="both fund weights"):
        rotation_exposure(w, e)


def test_rotation_rejects_mixed_holdings_dates():
    w, e = inputs()
    w.loc[w.fund.eq("SOXX"), "asof"] = "2026-12-15"
    with pytest.raises(ValueError, match="one dated holdings snapshot"):
        rotation_exposure(w, e)


def test_rotation_rejects_duplicate_ticker():
    w, e = inputs()
    w = pd.concat([w, w.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="Duplicate"):
        rotation_exposure(w, e)


def test_rotation_rejects_negative_transfers():
    w, e = inputs()
    e.loc[0, "transfer_usd"] = -1
    with pytest.raises(ValueError, match="positive"):
        rotation_exposure(w, e)


def test_supa_index_live_start_truncation():
    from flowlab.supa import compare_live_ntr

    a = pd.DataFrame({"date": ["2026-12-01", "2026-12-02", "2026-12-03"],
                      "ntr_level": [98, 100, 101]})
    b = pd.DataFrame({"date": ["2026-12-01", "2026-12-02", "2026-12-03"],
                      "ntr_level": [99, 100, 100.5]})
    aligned, report = compare_live_ntr(a, b)
    assert report["first_date"] == "2026-12-02"
    assert report["relative_compound_return"] == pytest.approx(101 / 100.5 - 1)
    assert report["annualized_tracking_error"] is None
    assert len(aligned) == 2


def test_supa_index_requires_live_overlap():
    from flowlab.supa import compare_live_ntr

    x = pd.DataFrame({"date": ["2026-11-26", "2026-11-27"], "ntr_level": [100, 101]})
    with pytest.raises(ValueError, match="overlapping live"):
        compare_live_ntr(x, x)


def test_supa_index_rejects_duplicate_dates():
    from flowlab.supa import compare_live_ntr

    x = pd.DataFrame({"date": ["2026-12-02", "2026-12-02"], "ntr_level": [100, 101]})
    with pytest.raises(ValueError, match="unique"):
        compare_live_ntr(x, x)


def test_supa_index_rejects_misaligned_live_dates():
    from flowlab.supa import compare_live_ntr

    a = pd.DataFrame({"date": ["2026-12-02", "2026-12-03"], "ntr_level": [100, 101]})
    b = pd.DataFrame({"date": ["2026-12-02"], "ntr_level": [100]})
    with pytest.raises(ValueError, match="calendars"):
        compare_live_ntr(a, b)
