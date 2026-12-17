"""Find amendments for the Tier1 funds inside their multi-series SEC trust."""

import json
from pathlib import Path

from flowlab.official_data import download_raw
from flowlab.tier1_filing import TRUST_CIK


FORMS = {"485APOS", "485BPOS", "497", "497K", "NPORT-P", "NPORT-P/A"}
SEC_SUBMISSIONS = f"https://data.sec.gov/submissions/CIK{TRUST_CIK}.json"
ARCHIVE_BASE = "https://www.sec.gov/Archives/edgar/data/890540"
NAMES = ("Tier1 Alpha Dynamic Allocation", "Tier1 Alpha Passive-Aware")


def recent_trust_filings(submissions: dict) -> list[dict]:
    data = submissions["filings"]["recent"]
    return [
        {"form": data["form"][i], "filing_date": data["filingDate"][i],
         "accession": acc, "document": data["primaryDocument"][i]}
        for i, acc in enumerate(data["accessionNumber"])
        if data["form"][i] in FORMS
    ]


def check_filings(outdir: Path, *, max_candidates: int = 20) -> list[dict]:
    outdir.mkdir(parents=True, exist_ok=True)
    source = outdir / "trust_submissions.json"
    download_raw(SEC_SUBMISSIONS, source, max_bytes=16_000_000)
    submissions = json.loads(source.read_text(encoding="utf-8"))
    candidates = recent_trust_filings(submissions)[:max_candidates]
    matching = []
    for row in candidates:
        accession = row["accession"].replace("-", "")
        url = f"{ARCHIVE_BASE}/{accession}/{row['document']}"
        dest = outdir / (accession + "_" + Path(row["document"]).name)
        download_raw(url, dest, max_bytes=16_000_000)
        body = dest.read_text(encoding="utf-8", errors="replace")
        if any(name.casefold() in body.casefold() for name in NAMES):
            matching.append({**row, "url": url, "local_copy": str(dest)})
    (outdir / "tier1_matched_filings.json").write_text(json.dumps(matching, indent=2))
    return matching


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--max-candidates", type=int, default=20)
    args = parser.parse_args()
    print(json.dumps(check_filings(args.output_dir, max_candidates=args.max_candidates), indent=2))


if __name__ == "__main__":
    main()
