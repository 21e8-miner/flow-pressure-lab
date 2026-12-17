"""Official source parsing and third-party history ingestion regressions."""

from __future__ import annotations

from io import BytesIO
import json
from zipfile import ZipFile

import pandas as pd
import pytest

from flowlab.mirror import parse_mirror_page, evaluate_mirror_creation_forecast
from flowlab.official_data import (
    concept_to_companyfacts, extract_nport_fund_holdings, nport_url,
    parse_sec_ticker_map,
)
from flowlab.sec_supply import parse_sec_companyfacts


def test_sec_cik_index_maps_actual_schema():
    obj = {"fields": ["cik", "name", "ticker", "exchange"],
           "data": [[320193, "Apple", "AAPL", "Nasdaq"], [1045810, "NVIDIA", "NVDA", "Nasdaq"]]}
    assert parse_sec_ticker_map(json.dumps(obj).encode()) == {"AAPL": 320193, "NVDA": 1045810}


def test_sec_companyconcept_reuses_filing_clock_without_backdating():
    obj = {"cik": 320193, "taxonomy": "dei", "tag": "EntityCommonStockSharesOutstanding",
           "units": {"shares": [
               {"form": "10-Q", "end": "2025-03-31", "filed": "2025-05-05", "val": 1000, "accn": "test-1"},
               {"form": "10-Q", "end": "2025-06-30", "filed": "2025-08-05", "val": 1010, "accn": "test-2"}]}}
    facts = concept_to_companyfacts(json.dumps(obj).encode(), 320193)
    result = parse_sec_companyfacts(facts, "AAPL")
    assert result.iloc[-1].available_on == pd.Timestamp("2025-08-06")
    assert result.iloc[-1].net_share_change_ratio == pytest.approx(.01)
    with pytest.raises(ValueError, match="CIK mismatch"):
        concept_to_companyfacts(json.dumps(obj).encode(), 123)


def test_official_nport_url_requires_published_quarter():
    assert nport_url("2026Q3").endswith("2026q3_nport.zip")
    with pytest.raises(ValueError, match="outside currently verified"):
        nport_url("2026Q4")


def test_nport_archive_filters_cik_series_and_reports_ticker_gap(tmp_path):
    path = tmp_path / "nport.zip"
    with ZipFile(path, "w") as z:
        z.writestr("SUBMISSION.tsv", "ACCESSION_NUMBER\tFILING_DATE\tREPORT_DATE\nA1\t2026-05-01\t2026-03-31\nB2\t2026-05-02\t2026-03-31\n")
        z.writestr("FUND_REPORTED_INFO.tsv", "ACCESSION_NUMBER\tSERIES_NAME\tNET_ASSETS\nA1\tSample Equity Fund\t2000\nB2\tOther Fund\t1000\n")
        z.writestr("FUND_REPORTED_HOLDING.tsv", "ACCESSION_NUMBER\tHOLDING_ID\tISSUER_NAME\tISSUER_CUSIP\tPERCENTAGE\nA1\t11\tCompany A\t111111111\t12.5\nB2\t12\tCompany B\t222222222\t5\n")
    report = extract_nport_fund_holdings(path, "Sample Equity", tmp_path / "output")
    assert report["matched_filings"] == 1
    assert report["reported_holdings"] == 1
    rows = pd.read_csv(report["holdings_file"])
    assert rows.iloc[0].weight_fraction == pytest.approx(.125)
    assert "ticker" not in rows.columns
    assert rows.iloc[0].ISSUER_CUSIP == 111111111


def test_mirror_parses_nav_and_shares_as_units():
    obj = {"ticker": "UPRO", "page": 1, "totalRows": 2,
           "headers": ["Date", "NAV", "Shares Outstanding", "Total Net Assets"],
           "rows": [{"Date": "Oct 29 2026", "NAV": "10", "Shares Outstanding": "1200000", "Total Net Assets": "12000000"},
                    {"Date": "Oct 30 2026", "NAV": "10.5", "Shares Outstanding": "1250000", "Total Net Assets": "13125000"}]}
    rows, meta = parse_mirror_page(json.dumps(obj).encode(), "UPRO")
    assert rows.iloc[-1].shares_outstanding == 1250000
    assert rows.iloc[-1].date == "2026-10-30"
    assert meta["rows"] == 2
    obj["rows"][1]["Total Net Assets"] = "12000000"
    with pytest.raises(ValueError, match="does not match"):
        parse_mirror_page(json.dumps(obj).encode(), "UPRO")


def test_mirror_forecast_uses_only_prior_sessions():
    rows = pd.DataFrame({"date": pd.bdate_range("2026-07-01", periods=9).strftime("%Y-%m-%d"),
                         "fund": "TEST", "shares_outstanding": [100, 100, 105, 105, 110, 115, 110, 105, 105]})
    evaluated = evaluate_mirror_creation_forecast(rows, "2026-07-07", "2026-07-13")
    assert evaluated.iloc[0].observations == 5
    modified = rows.copy()
    modified.loc[modified.date == "2026-07-13", "shares_outstanding"] = 9999
    a = evaluate_mirror_creation_forecast(rows, "2026-07-08", "2026-07-08")
    b = evaluate_mirror_creation_forecast(modified, "2026-07-08", "2026-07-08")
    assert a.iloc[0].rmse_ewma == pytest.approx(b.iloc[0].rmse_ewma)
