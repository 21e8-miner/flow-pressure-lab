"""Official SEC and ProShares-source downloads with replayable raw snapshots."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

import pandas as pd

from .sec_supply import parse_sec_companyfacts
from .vendors import USER_AGENT

SEC_TICKERS = "https://www.sec.gov/files/company_tickers_exchange.json"
SEC_CONCEPT = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/{taxonomy}/{concept}.json"
SEC_NPORT = "https://www.sec.gov/files/dera/data/form-n-port-data-sets/{year}q{quarter}_nport.zip"
SEC_NPORT_DOC = "https://www.sec.gov/files/nport_readme.pdf"
SEC_COMPANYFACTS_BULK = "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip"
SEC_SUBMISSIONS_BULK = "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip"
PROSHARES_NAV = "https://accounts.profunds.com/etfdata/historical_nav.csv"
PROSHARES_HOLDINGS = "https://accounts.profunds.com/etfdata/psdlyhld.csv"


def official_source_manifest() -> dict:
    return {
        "sec_ticker_cik": SEC_TICKERS,
        "sec_companyconcept_template": SEC_CONCEPT,
        "sec_companyfacts_bulk": SEC_COMPANYFACTS_BULK,
        "sec_submissions_bulk": SEC_SUBMISSIONS_BULK,
        "sec_nport_template": SEC_NPORT,
        "sec_nport_schema": SEC_NPORT_DOC,
        "proshares_historical_nav_all": PROSHARES_NAV,
        "proshares_current_holdings_all": PROSHARES_HOLDINGS,
        "identity": USER_AGENT,
        "limitations": "Listing an official source or reading its page is not proof that a raw download succeeded.",
    }


def download_raw(url: str, dest: Path, *, max_bytes: int) -> dict:
    """Download bytes once, bounded by size, with provenance written after success."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    digest = hashlib.sha256()
    count = 0
    temp = dest.with_suffix(dest.suffix + ".part")
    try:
        with urlopen(request, timeout=90) as response, temp.open("wb") as out:
            while block := response.read(1024 * 1024):
                count += len(block)
                if count > max_bytes:
                    raise ValueError(f"File exceeds {max_bytes} bytes: {url}")
                digest.update(block)
                out.write(block)
        if count == 0:
            raise ValueError(f"Empty response from {url}")
        temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)
    meta = {"url": url, "path": str(dest), "bytes": count, "sha256": digest.hexdigest(),
            "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
            "http_identity": USER_AGENT}
    dest.with_suffix(dest.suffix + ".source.json").write_text(json.dumps(meta, indent=2))
    return meta


def parse_sec_ticker_map(data: bytes) -> dict[str, int]:
    raw = json.loads(data)
    fields = raw["fields"]
    ix = {name.lower(): i for i, name in enumerate(fields)}
    return {str(row[ix["ticker"]]).upper(): int(row[ix["cik"]])
            for row in raw["data"] if row[ix["ticker"]]}


def concept_to_companyfacts(data: bytes, cik: int) -> dict:
    raw = json.loads(data)
    if int(raw["cik"]) != cik:
        raise ValueError("SEC concept CIK mismatch")
    taxonomy, tag = raw["taxonomy"], raw["tag"]
    return {"cik": cik, "facts": {taxonomy: {tag: {"units": raw["units"]}}}}


def sync_sec_shares(tickers: list[str], root: Path) -> dict:
    """Download official DEI share facts and use original filing dates, not scrape time."""
    root.mkdir(parents=True, exist_ok=True)
    raw_dir = root / "raw" / "sec"
    ticker_path = raw_dir / "company_tickers_exchange.json"
    map_meta = download_raw(SEC_TICKERS, ticker_path, max_bytes=5_000_000)
    mapping = parse_sec_ticker_map(ticker_path.read_bytes())
    snapshots = []
    sources = []
    for ticker in dict.fromkeys(t.upper() for t in tickers):
        if ticker not in mapping:
            raise ValueError(f"{ticker} is absent from SEC ticker/CIK map")
        cik = mapping[ticker]
        concept = "EntityCommonStockSharesOutstanding"
        url = SEC_CONCEPT.format(cik=cik, taxonomy="dei", concept=concept)
        path = raw_dir / f"{ticker}-{concept}.json"
        info = download_raw(url, path, max_bytes=12_000_000)
        facts = concept_to_companyfacts(path.read_bytes(), cik)
        share_rows = parse_sec_companyfacts(facts, ticker)
        share_rows["source_url"] = url
        snapshots.append(share_rows)
        sources.append({"ticker": ticker, "cik": cik, "observations": len(share_rows), **info})
    merged = pd.concat(snapshots, ignore_index=True)
    outfile = root / "sec_shares_official.csv"
    merged.to_csv(outfile, index=False)
    report = {"ticker_map": map_meta, "sources": sources, "rows": len(merged),
              "output": str(outfile),
              "warning": "Reported share changes are quarterly positioning proxies, not actual sell orders; historical filing dates are disclosure dates, not scrape dates."}
    (root / "sec_sync_report.json").write_text(json.dumps(report, indent=2))
    return report


def nport_url(quarter: str) -> str:
    match = re.fullmatch(r"(20\d{2})[Qq]([1-4])", quarter)
    if not match:
        raise ValueError("Quarter must use YYYYQ1 ... YYYYQ4")
    year, q = map(int, match.groups())
    if (year, q) < (2019, 4) or (year, q) > (2026, 3):
        raise ValueError("Quarter outside currently verified SEC archive listing, 2019Q4–2026Q3")
    return SEC_NPORT.format(year=year, quarter=q)


def sync_nport(quarter: str, root: Path) -> dict:
    url = nport_url(quarter)
    path = root / "raw" / "sec_nport" / f"{quarter.upper()}.zip"
    meta = download_raw(url, path, max_bytes=900_000_000)
    with ZipFile(path) as z:
        meta["tables"] = [Path(name).name for name in z.namelist() if name.lower().endswith((".tsv", ".txt"))]
    return meta


def _nport_table(z: ZipFile, name: str, *, chunksize: int | None = None):
    matches = [p for p in z.namelist() if Path(p).stem.upper() == name.upper()
               and p.lower().endswith((".tsv", ".txt"))]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one N-PORT {name} text table; found: {matches}")
    return pd.read_csv(z.open(matches[0]), sep="\t", dtype=str, chunksize=chunksize,
                       low_memory=False)


def extract_nport_fund_holdings(archive: Path, fund_name: str, output_dir: Path) -> dict:
    """Filter a quarterly SEC archive down to a named series with original IDs."""
    if not fund_name.strip():
        raise ValueError("Specify a fund/series name fragment")
    with ZipFile(archive) as z:
        submissions = _nport_table(z, "SUBMISSION")
        info = _nport_table(z, "FUND_REPORTED_INFO")
        funds = info[info["SERIES_NAME"].fillna("").str.contains(fund_name, case=False, regex=False)].copy()
        if funds.empty:
            raise ValueError(f"No matching N-PORT series for {fund_name!r}")
        needed = {"ACCESSION_NUMBER", "SERIES_NAME", "NET_ASSETS"}
        if not needed.issubset(funds.columns):
            raise ValueError("N-PORT fund table missing required SEC columns")
        filing = submissions[["ACCESSION_NUMBER", "FILING_DATE", "REPORT_DATE"]]
        funds = funds.merge(filing, on="ACCESSION_NUMBER", validate="many_to_one")
        accessions = set(funds["ACCESSION_NUMBER"])
        matches = []
        for chunk in _nport_table(z, "FUND_REPORTED_HOLDING", chunksize=125_000):
            part = chunk[chunk["ACCESSION_NUMBER"].isin(accessions)]
            if not part.empty:
                matches.append(part)
        if not matches:
            raise ValueError("Matching fund reports contain no holdings")
        holdings = pd.concat(matches, ignore_index=True)
        holdings = holdings.merge(funds[["ACCESSION_NUMBER", "SERIES_NAME", "NET_ASSETS", "FILING_DATE", "REPORT_DATE"]],
                                  on="ACCESSION_NUMBER", validate="many_to_one")
        holdings["PERCENTAGE"] = pd.to_numeric(holdings["PERCENTAGE"], errors="coerce")
        holdings["weight_fraction"] = holdings["PERCENTAGE"] / 100
        output_dir.mkdir(parents=True, exist_ok=True)
        out = output_dir / "nport_fund_holdings.csv"
        holdings.to_csv(out, index=False)
        fpath = output_dir / "nport_selected_funds.csv"
        funds.to_csv(fpath, index=False)
        report = {"archive": str(archive), "fund_name_query": fund_name,
                  "matched_filings": len(funds), "reported_holdings": len(holdings),
                  "holdings_file": str(out), "funds_file": str(fpath),
                  "availability": "SEC ZIP is a currently public historical archive. Do not treat REPORT_DATE or FILING_DATE as a verified intraday time a holding became public.",
                  "warning": "SEC N-PORT holdings can include derivatives. Issuer CUSIP is not a guaranteed ticker mapping. Do not backfill into daily current-holdings tables."}
        (output_dir / "nport_extract_report.json").write_text(json.dumps(report, indent=2))
        return report
