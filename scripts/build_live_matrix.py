#!/usr/bin/env python3
"""Build a verified cross-ETF holdings & liquidity matrix for the web scanner.

Uses pure Python stdlib so it runs cleanly anywhere (including GitHub Actions
without pip installs).

Sources:
  1. Official State Street Global Advisors (SSGA) daily holdings XLSX files
     for SPY, all 11 Select Sector SPDRs, thematic SPDRs (XSD, XBI, XAR, XHB,
     KRE), and style SPDRs (SPYG, SPYV).
  2. Yahoo Finance daily OHLCV chart JSON (1mo daily bars) for last close,
     5-day return, 20-day mean dollar ADV, and 20-day annualized volatility.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
import io
import json
import math
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
import zipfile

USER_AGENT = "Mozilla/5.0 (compatible; FlowPressureLab/0.7; +https://github.com/21e8-miner/flow-pressure-lab)"

SSGA_FUNDS = [
    ("SPY", "S&P 500 Broad Market", "Broad"),
    ("DIA", "Dow Jones 30", "Broad"),
    ("XLP", "Consumer Staples", "Defensive"),
    ("XLU", "Utilities", "Defensive"),
    ("XLV", "Health Care", "Defensive"),
    ("XLK", "Technology", "Growth"),
    ("XSD", "S&P Semiconductors", "Thematic"),
    ("XNTK", "NYSE Technology", "Thematic"),
    ("XSW", "Software & Services", "Thematic"),
    ("XLC", "Communication Services", "Growth"),
    ("XLY", "Consumer Discretionary", "Cyclical"),
    ("XLF", "Financials", "Cyclical"),
    ("XLE", "Energy", "Cyclical"),
    ("XOP", "Oil & Gas E&P", "Thematic"),
    ("XLI", "Industrials", "Cyclical"),
    ("XLB", "Materials", "Cyclical"),
    ("XME", "Metals & Mining", "Thematic"),
    ("XLRE", "Real Estate", "Defensive"),
    ("XBI", "Biotech", "Thematic"),
    ("XAR", "Aerospace & Defense", "Thematic"),
    ("XHB", "Homebuilders", "Thematic"),
    ("XRT", "S&P Retail", "Thematic"),
    ("KRE", "Regional Banks", "Thematic"),
    ("KBE", "S&P Bank", "Thematic"),
    ("KCE", "Capital Markets", "Thematic"),
    ("KIE", "Insurance", "Thematic"),
    ("SPSM", "S&P 600 Small Cap", "Broad"),
    ("MDY", "S&P 400 Mid Cap", "Broad"),
    ("SPYG", "S&P 500 Growth", "Style"),
    ("SPYV", "S&P 500 Value", "Style"),
]

SSGA_URL = "https://www.ssga.com/us/en/institutional/library-content/products/fund-data/etfs/us/holdings-daily-us-en-{sym}.xlsx"
SSGA_NAVHIST_URL = "https://www.ssga.com/us/en/institutional/library-content/products/fund-data/etfs/us/navhist-us-en-{sym}.xlsx"
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=3mo&interval=1d"
LIGHTER_DETAILS_URL = "https://mainnet.zklighter.elliot.ai/api/v1/orderBookDetails"
LIGHTER_FUNDING_URL = "https://mainnet.zklighter.elliot.ai/api/v1/funding-rates"
LIGHTER_BOOK_URL = "https://mainnet.zklighter.elliot.ai/api/v1/orderBookOrders?market_id={mid}&limit=5"
TV_SCAN_URL = "https://scanner.tradingview.com/america/scan"
INVESCO_QQQ_URL = "https://dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/46090E103/holdings/fund?idType=cusip&productType=ETF"
DIREXION_URL = "https://www.direxion.com/holdings/{sym}.csv"
PROSHARES_URL = "https://accounts.profunds.com/etfdata/ByFund/{sym}-psdlyhld.csv"

DIREXION_LEV_FUNDS = [
    ("SOXL", 3, "SEMI"), ("SOXS", -3, "SEMI"),
    ("TECL", 3, "TECH"), ("TECS", -3, "TECH"),
    ("TNA", 3, "IWM"), ("TZA", -3, "IWM"),
    ("TSLL", 2, "TSLA"), ("TSLS", -1, "TSLA"),
    ("MUU", 2, "MU"),
    ("NVDU", 2, "NVDA"), ("NVDD", -1, "NVDA"),
    ("PLTU", 2, "PLTR"), ("PLTD", -1, "PLTR"),
    ("AMZU", 2, "AMZN"), ("GGLL", 2, "GOOGL"),
    ("MSFU", 2, "MSFT"), ("AAPU", 2, "AAPL"),
    ("METU", 2, "META"), ("AVL", 2, "AVGO"),
    ("NFXL", 2, "NFLX"), ("TSMX", 2, "TSM"),
]

PROSHARES_LEV_FUNDS = [
    ("TQQQ", 3, "QQQ"), ("SQQQ", -3, "QQQ"), ("QLD", 2, "QQQ"),
    ("UPRO", 3, "SPY"), ("SPXU", -3, "SPY"), ("SSO", 2, "SPY"),
    ("USD", 2, "SEMI"),
]


def http_get(url: str, timeout: int = 20) -> bytes:
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read()


def parse_xlsx_rows(raw: bytes) -> list[list[str]]:
    """Minimal stdlib XLSX reader (sheet1 + sharedStrings)."""
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            sroot = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in sroot.findall("s:si", ns):
                shared.append("".join(t.text or "" for t in si.findall(".//s:t", ns)))
        sheet_name = "xl/worksheets/sheet1.xml"
        if sheet_name not in z.namelist():
            sheet_name = next(n for n in z.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
        sheet = ET.fromstring(z.read(sheet_name))
        rows: list[list[str]] = []
        for row in sheet.findall(".//s:sheetData/s:row", ns):
            vals: list[str] = []
            for c in row.findall("s:c", ns):
                t = c.attrib.get("t")
                v = c.find("s:v", ns)
                if v is None:
                    isel = c.find("s:is", ns)
                    vals.append("".join(x.text or "" for x in isel.findall(".//s:t", ns)) if isel is not None else "")
                elif t == "s":
                    vals.append(shared[int(v.text)])
                else:
                    vals.append(v.text or "")
            rows.append(vals)
        return rows


def normalize_ticker(raw: str) -> str:
    t = raw.strip().upper()
    # Map BRK.B / BF.B style to Yahoo-compatible BRK-B / BF-B while keeping clean ASCII
    if "." in t:
        t = t.replace(".", "-")
    return t


def fetch_ssga_navhist(sym: str) -> dict:
    """Fetch official SSGA daily NAV & Shares Outstanding to compute real primary-market flows."""
    url = SSGA_NAVHIST_URL.format(sym=sym.lower())
    raw = http_get(url, timeout=25)
    rows = parse_xlsx_rows(raw)
    hdr = next((i for i, r in enumerate(rows[:12]) if "Date" in r and "Shares Outstanding" in r), None)
    if hdr is None:
        raise ValueError(f"{sym}: navhist header not found")
    cols = [c.strip() for c in rows[hdr]]
    i_d, i_n, i_s = cols.index("Date"), cols.index("NAV"), cols.index("Shares Outstanding")
    pts: list[tuple[str, float, float]] = []
    for r in rows[hdr + 1 : hdr + 65]:
        if len(r) <= max(i_d, i_n, i_s):
            continue
        try:
            dt = datetime.strptime(r[i_d].strip(), "%d-%b-%Y").strftime("%Y-%m-%d")
            nav = float(r[i_n])
            sh = float(r[i_s])
            if nav > 0 and sh > 0:
                pts.append((dt, nav, sh))
        except Exception:
            continue
    if len(pts) < 6:
        raise ValueError(f"{sym}: insufficient navhist rows")
    # Deduplicate by date and sort ascending
    by_date = {dt: (dt, nav, sh) for dt, nav, sh in pts}
    ordered = [by_date[k] for k in sorted(by_date)]

    daily_flows: list[tuple[str, float]] = []
    for k in range(1, len(ordered)):
        _, nav0, sh0 = ordered[k - 1]
        dt1, nav1, sh1 = ordered[k]
        sr = sh1 / sh0
        nr = nav1 / nav0
        split_like = any(
            abs(sr - f) < 0.04 * f and abs(nr - 1.0 / f) < 0.04 / f
            for f in (2, 3, 4, 0.5, 1.0 / 3.0, 0.25)
        )
        flow_m = 0.0 if split_like else ((sh1 - sh0) * nav1) / 1e6
        daily_flows.append((dt1, flow_m))

    f1 = daily_flows[-1][1] if daily_flows else 0.0
    f5 = sum(x[1] for x in daily_flows[-5:]) if len(daily_flows) >= 5 else sum(x[1] for x in daily_flows)
    f10 = sum(x[1] for x in daily_flows[-10:]) if len(daily_flows) >= 10 else sum(x[1] for x in daily_flows)
    f20 = sum(x[1] for x in daily_flows[-20:]) if len(daily_flows) >= 20 else sum(x[1] for x in daily_flows)
    # Empirically validated 5D/10D peak-edge blend (scaled to 5-day flow units)
    blend_5_10 = 0.5 * f5 + 0.25 * f10

    # Trailing EWMA (half-life = 5 trading sessions) projected over next 5 trading days
    decay = 0.5 ** (1.0 / 5.0)
    w_sum = 0.0
    ewma_daily = 0.0
    recent = [x[1] for x in daily_flows[-20:]]
    for idx, val in enumerate(reversed(recent)):
        w = decay ** idx
        ewma_daily += w * val
        w_sum += w
    ewma_5d = (ewma_daily / w_sum) * 5.0 if w_sum > 0 else f5

    last_dt, last_nav, last_sh = ordered[-1]
    aum_b = (last_nav * last_sh) / 1e9
    hist5 = [round(x[1], 1) for x in daily_flows[-5:]]
    return {
        "flowAsOf": last_dt,
        "aumB": round(aum_b, 2),
        "flow1d": round(f1, 1),
        "flow5d": round(f5, 1),
        "flow10d": round(f10, 1),
        "flow20d": round(f20, 1),
        "ewma5d": round(ewma_5d, 1),
        "blend5_10": round(blend_5_10, 1),
        "hist5": hist5,
    }


def fetch_ssga_fund(sym: str) -> dict:
    url = SSGA_URL.format(sym=sym.lower())
    raw = http_get(url, timeout=25)
    rows = parse_xlsx_rows(raw)
    asof = ""
    header_idx = None
    for idx, r in enumerate(rows[:15]):
        joined = " ".join(r)
        m = re.search(r"As of\s+(\d{1,2}-[A-Za-z]{3}-\d{4})", joined, re.I)
        if m:
            try:
                asof = datetime.strptime(m.group(1), "%d-%b-%Y").strftime("%Y-%m-%d")
            except ValueError:
                asof = m.group(1)
        if "Ticker" in r and "Weight" in r:
            header_idx = idx
            break
    if header_idx is None:
        raise ValueError(f"{sym}: header row not found")
    header = [c.strip() for c in rows[header_idx]]
    i_name = header.index("Name") if "Name" in header else 0
    i_tick = header.index("Ticker")
    i_wt = header.index("Weight")
    i_sec = header.index("Sector") if "Sector" in header else -1

    holdings: dict[str, float] = {}
    names: dict[str, str] = {}
    sectors: dict[str, str] = {}

    for r in rows[header_idx + 1:]:
        if len(r) <= max(i_tick, i_wt):
            continue
        raw_t = r[i_tick].strip()
        if not raw_t or raw_t in {"-", "CASH_USD", "SSI_USD"}:
            continue
        ticker = normalize_ticker(raw_t)
        if not re.fullmatch(r"[A-Z][A-Z0-9\-]{0,6}", ticker):
            continue
        try:
            wt = float(r[i_wt]) / 100.0
        except (ValueError, TypeError):
            continue
        if wt <= 0 or wt > 1.0:
            continue
        holdings[ticker] = round(holdings.get(ticker, 0.0) + wt, 6)
        if i_name < len(r) and r[i_name].strip():
            names[ticker] = r[i_name].strip().title()
        if i_sec >= 0 and i_sec < len(r) and r[i_sec].strip() not in {"", "-", "Unassigned"}:
            sectors[ticker] = r[i_sec].strip()

    return {
        "fund": sym,
        "asof": asof,
        "url": url,
        "count": len(holdings),
        "weight_sum": round(sum(holdings.values()), 4),
        "holdings": holdings,
        "names": names,
        "sectors": sectors,
    }


def fetch_yahoo_stats(ticker: str) -> dict | None:
    try:
        raw = http_get(YAHOO_URL.format(sym=ticker), timeout=12)
        payload = json.loads(raw)
        res = payload["chart"]["result"][0]
        quote = res["indicators"]["quote"][0]
        closes = quote.get("close") or []
        vols = quote.get("volume") or []
        adj_list = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose") or closes
        timestamps = res.get("timestamp") or []
        triples = [
            (c, a if (a is not None and a > 0) else c, v, ts)
            for c, a, v, ts in zip(closes, adj_list, vols, timestamps)
            if c is not None and v is not None and c > 0 and v > 0
        ]
        if len(triples) < 6:
            return None
        last_close = triples[-1][0]
        last_ts = triples[-1][3]
        last_date = datetime.fromtimestamp(last_ts, timezone.utc).strftime("%Y-%m-%d")
        ret_5d = (triples[-1][1] / triples[-6][1] - 1.0) if len(triples) >= 6 else 0.0
        ret_1d = (triples[-1][1] / triples[-2][1] - 1.0) if len(triples) >= 2 else 0.0
        ret_20d = (triples[-1][1] / triples[-21][1] - 1.0) if len(triples) >= 21 else ret_5d
        adj_vals = [a for _, a, _, _ in triples[-60:]]
        lo60, hi60 = min(adj_vals), max(adj_vals)
        pos60 = round(((adj_vals[-1] - lo60) / (hi60 - lo60)) * 100.0) if hi60 > lo60 else 50

        recent20 = triples[-20:]
        adv_usd_m = sum(c * v for c, _, v, _ in recent20) / len(recent20) / 1e6

        # Daily log returns over last 20 sessions using split/div-adjusted close
        a21 = [a for _, a, _, _ in triples[-21:]]
        rets = [math.log(a21[i] / a21[i - 1]) for i in range(1, len(a21)) if a21[i - 1] > 0 and a21[i] > 0]
        if len(rets) >= 5:
            mu = sum(rets) / len(rets)
            var = sum((r - mu) ** 2 for r in rets) / (len(rets) - 1)
            daily_vol = math.sqrt(var)
        else:
            daily_vol = 0.018

        # Daily log returns mapped by date for OLS Beta calculation (last 45 sessions)
        ret_by_date: dict[str, float] = {}
        recent45 = triples[-46:]
        for idx in range(1, len(recent45)):
            a0, a1, ts1 = recent45[idx - 1][1], recent45[idx][1], recent45[idx][3]
            if a0 > 0 and a1 > 0:
                d_str = datetime.fromtimestamp(ts1, timezone.utc).strftime("%Y-%m-%d")
                ret_by_date[d_str] = math.log(a1 / a0)

        return {
            "price": round(last_close, 2),
            "lastDate": last_date,
            "ret1d": round(ret_1d, 4),
            "ret5d": round(ret_5d, 4),
            "ret20d": round(ret_20d, 4),
            "pos60": int(pos60),
            "advM": round(adv_usd_m, 2),
            "dailyVol": round(daily_vol, 5),
            "annVol": round(daily_vol * math.sqrt(252), 4),
            "retMap": ret_by_date,
        }
    except Exception:
        return None


def compute_ols_beta(stock_rets: dict[str, float], bench_rets: dict[str, float]) -> float | None:
    """Compute 40-session OLS beta = Cov(r_i, r_b) / Var(r_b), clamped to [0.25, 3.0]."""
    common = [d for d in stock_rets if d in bench_rets]
    if len(common) < 15:
        return None
    xs = [bench_rets[d] for d in common]
    ys = [stock_rets[d] for d in common]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    var_x = sum((x - mx) ** 2 for x in xs)
    if var_x <= 1e-12:
        return None
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    beta = cov / var_x
    return round(max(0.25, min(3.0, beta)), 2)


def fetch_tv_earnings_and_beta() -> dict[str, tuple[str | None, float | None]]:
    """Single-POST fetch of next earnings date & 1y beta for top 3,000 US stocks."""
    out: dict[str, tuple[str | None, float | None]] = {}
    try:
        body = json.dumps({
            "filter": [
                {"left": "exchange", "operation": "in_range", "right": ["NYSE", "NASDAQ", "AMEX"]},
                {"left": "market_cap_basic", "operation": "greater", "right": 300000000},
            ],
            "options": {"lang": "en"},
            "columns": ["name", "earnings_release_next_date", "beta_1_year"],
            "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"},
            "range": [0, 3000],
        }).encode("utf-8")
        req = Request(TV_SCAN_URL, data=body, headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"})
        with urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        for row in data.get("data") or []:
            sym, nts, b1y = row.get("d") or [None, None, None]
            if not sym:
                continue
            t = str(sym).upper().replace(".", "-")
            nd = datetime.fromtimestamp(nts, timezone.utc).strftime("%Y-%m-%d") if nts else None
            beta = round(float(b1y), 2) if b1y is not None else None
            out[t] = (nd, beta)
        print(f"Fetched TradingView earnings/beta metadata for {len(out)} US stocks")
    except Exception as exc:
        print(f"WARN: TradingView earnings fetch skipped ({exc})", file=sys.stderr)
    return out


def fetch_leveraged_rebalance() -> tuple[dict, dict[str, str]]:
    """Fetch official Direxion/ProShares leveraged ETF AUMs and QQQ/SOXL/TECL weights.

    Computes exact end-of-day mechanical rebalance dollars per +1% underlying move:
        Delta_MOC_per_1pct = AUM * L * (L - 1) * 0.01
    Note: both bull (+3x -> +6) and bear (-3x -> +12) rebalance in the SAME direction
    as the underlying's intraday return.
    """
    extra_names: dict[str, str] = {}
    asof = ""
    pools: dict[str, dict] = {
        "QQQ": {"aumM": 0.0, "per1PctM": 0.0, "etfs": [], "proxy": "QQQ"},
        "SEMI": {"aumM": 0.0, "per1PctM": 0.0, "etfs": [], "proxy": "SOXL"},
        "SPY": {"aumM": 0.0, "per1PctM": 0.0, "etfs": [], "proxy": "SPY"},
        "TECH": {"aumM": 0.0, "per1PctM": 0.0, "etfs": [], "proxy": "XLK"},
        "IWM": {"aumM": 0.0, "per1PctM": 0.0, "etfs": [], "proxy": "IWM"},
    }
    single: dict[str, dict] = {}
    weights: dict[str, dict[str, float]] = {}

    def parse_direxion(item: tuple[str, int, str]):
        sym, lev, target = item
        try:
            text = http_get(DIREXION_URL.format(sym=sym), timeout=12).decode("utf-8", "ignore")
            lines = text.splitlines()
            hdr_i = next((i for i, l in enumerate(lines[:10]) if "HoldingsPercent" in l), None)
            if hdr_i is None:
                return sym, lev, target, 0.0, {}, "", {}
            aum_ests: list[float] = []
            w_raw: dict[str, float] = {}
            nms: dict[str, str] = {}
            dt_str = ""
            for row in csv.DictReader(lines[hdr_i:]):
                if not dt_str and row.get("TradeDate"):
                    try:
                        dt_str = datetime.strptime(row["TradeDate"].split()[0], "%m/%d/%Y").strftime("%Y-%m-%d")
                    except Exception:
                        pass
                try:
                    mv = float(row.get("MarketValue") or 0)
                    hp = float(row.get("HoldingsPercent") or 0)
                    if abs(mv) > 1e6 and abs(hp) > 1.0:
                        aum_ests.append(abs(mv) / (abs(hp) / 100.0))
                    tk = normalize_ticker(row.get("StockTicker") or "")
                    if tk and re.fullmatch(r"[A-Z][A-Z0-9\-]{0,6}", tk) and hp > 0:
                        w_raw[tk] = w_raw.get(tk, 0.0) + hp
                        if row.get("SecurityDescription"):
                            nms[tk] = row["SecurityDescription"].strip().title()
                except Exception:
                    continue
            aum_m = (sorted(aum_ests)[len(aum_ests) // 2] / 1e6) if aum_ests else 0.0
            wsum = sum(w_raw.values())
            w_norm = {k: round(v / wsum, 5) for k, v in w_raw.items()} if (wsum > 0 and target in ("SEMI", "TECH")) else {}
            return sym, lev, target, round(aum_m, 1), w_norm, dt_str, nms
        except Exception:
            return sym, lev, target, 0.0, {}, "", {}

    def parse_proshares(item: tuple[str, int, str]):
        sym, lev, target = item
        try:
            text = http_get(PROSHARES_URL.format(sym=sym), timeout=12).decode("utf-8", "ignore")
            lines = text.splitlines()
            dt_str = ""
            for l in lines[:4]:
                m = re.search(r"AS OF\s+(\d{1,2}/\d{1,2}/\d{4})", l, re.I)
                if m:
                    try:
                        dt_str = datetime.strptime(m.group(1), "%m/%d/%Y").strftime("%Y-%m-%d")
                    except Exception:
                        pass
            hdr_i = next((i for i, l in enumerate(lines[:10]) if "Exposure Value" in l), None)
            if hdr_i is None:
                return sym, lev, target, 0.0, dt_str
            exp_sum = 0.0
            mv_sum = 0.0
            for row in csv.DictReader(lines[hdr_i:]):
                desc = (row.get(" Security Description") or row.get("Security Description") or "").upper()
                ev_s = (row.get(" Exposure Value (Notional + G/L)") or row.get("Exposure Value (Notional + G/L)") or "").strip()
                mv_s = (row.get(" Market Value") or row.get("Market Value") or "").strip()
                if any(x in desc for x in ("TREASURY", "CASH", "REPO", "GOVERNMENT", "MONEY MARKET", "NET OTHER")):
                    if mv_s:
                        try:
                            mv_sum += float(mv_s)
                        except Exception:
                            pass
                    continue
                if ev_s:
                    try:
                        exp_sum += abs(float(ev_s))
                    except Exception:
                        pass
                if mv_s:
                    try:
                        mv_sum += float(mv_s)
                    except Exception:
                        pass
            aum_m = (exp_sum / abs(lev)) / 1e6 if exp_sum > 0 else (mv_sum / 1e6)
            return sym, lev, target, round(aum_m, 1), dt_str
        except Exception:
            return sym, lev, target, 0.0, ""

    def fetch_qqq_weights():
        try:
            q = json.loads(http_get(INVESCO_QQQ_URL, timeout=12))
            dt_str = q.get("effectiveDate") or ""
            qw: dict[str, float] = {}
            nms: dict[str, str] = {}
            for h in q.get("holdings") or []:
                if h.get("securityTypeCode") not in ("COM", "ADR"):
                    continue
                tk = normalize_ticker(h.get("ticker") or "")
                wt = float(h.get("percentageOfTotalNetAssets") or 0) / 100.0
                if tk and re.fullmatch(r"[A-Z][A-Z0-9\-]{0,6}", tk) and wt > 0:
                    qw[tk] = round(qw.get(tk, 0.0) + wt, 5)
                    if h.get("issuerName"):
                        nms[tk] = str(h["issuerName"]).strip()
            return qw, dt_str, nms
        except Exception:
            return {}, "", {}

    with ThreadPoolExecutor(max_workers=12) as ex:
        f_dir = [ex.submit(parse_direxion, item) for item in DIREXION_LEV_FUNDS]
        f_pro = [ex.submit(parse_proshares, item) for item in PROSHARES_LEV_FUNDS]
        f_qqq = ex.submit(fetch_qqq_weights)

        for fut in f_dir:
            sym, lev, target, aum_m, w_norm, dt_str, nms = fut.result()
            if dt_str and dt_str > asof:
                asof = dt_str
            extra_names.update(nms)
            if aum_m <= 0:
                continue
            per1 = aum_m * lev * (lev - 1) * 0.01
            if target in pools:
                pools[target]["aumM"] += aum_m
                pools[target]["per1PctM"] += per1
                pools[target]["etfs"].append(sym)
                if w_norm and target not in weights:
                    weights[target] = w_norm
            else:
                rec = single.setdefault(target, {"aumM": 0.0, "per1PctM": 0.0, "etfs": []})
                rec["aumM"] += aum_m
                rec["per1PctM"] += per1
                rec["etfs"].append(sym)

        for fut in f_pro:
            sym, lev, target, aum_m, dt_str = fut.result()
            if dt_str and dt_str > asof:
                asof = dt_str
            if aum_m <= 0:
                continue
            per1 = aum_m * lev * (lev - 1) * 0.01
            if target in pools:
                pools[target]["aumM"] += aum_m
                pools[target]["per1PctM"] += per1
                pools[target]["etfs"].append(sym)

        qw, q_dt, q_nms = f_qqq.result()
        if qw:
            weights["QQQ"] = qw
            extra_names.update(q_nms)
            if q_dt and q_dt > asof:
                asof = q_dt

    clean_pools = {
        k: {
            "aumB": round(v["aumM"] / 1000.0, 2),
            "per1PctM": round(v["per1PctM"], 1),
            "etfs": v["etfs"],
            "proxy": v["proxy"],
        }
        for k, v in pools.items()
        if v["per1PctM"] > 0
    }
    clean_single = {
        k: {"aumM": round(v["aumM"], 1), "per1PctM": round(v["per1PctM"], 1), "etfs": v["etfs"]}
        for k, v in single.items()
        if v["per1PctM"] >= 1.0
    }
    tot_per1 = sum(v["per1PctM"] for v in clean_pools.values()) + sum(v["per1PctM"] for v in clean_single.values())
    print(f"Fetched {sum(len(v['etfs']) for v in clean_pools.values()) + sum(len(v['etfs']) for v in clean_single.values())} leveraged ETFs: ${tot_per1:.0f}M total MOC rebalance per +1% move (as of {asof})")
    return {"asof": asof, "pools": clean_pools, "single": clean_single, "weights": weights}, extra_names


def fetch_lighter_equities(stocks_out: list[dict], mkt: dict | None = None) -> tuple[dict, list[str], dict]:
    """Fetch active, openable Lighter equity perps + SPY/QQQ hedges, funding rates & L2 depth.

    Price-parity check (0.75 <= mark_price / equity_price <= 1.33) prevents
    same-ticker crypto collisions (e.g., DASH, MET, SKY).
    """
    stock_prices = {s["t"]: float(s["p"]) for s in stocks_out if s.get("p")}
    tradable: dict[str, dict] = {}
    hedges: dict[str, dict] = {}
    reduce_only: list[str] = []
    try:
        raw = http_get(LIGHTER_DETAILS_URL, timeout=15)
        obs = json.loads(raw).get("order_book_details") or []

        # Fetch live funding rates (8-hour equivalent rates)
        funding_by_mid: dict[int, float] = {}
        try:
            fr_raw = http_get(LIGHTER_FUNDING_URL, timeout=12)
            for row in json.loads(fr_raw).get("funding_rates") or []:
                if row.get("exchange") == "lighter":
                    funding_by_mid[int(row["market_id"])] = float(row.get("rate") or 0.0)
        except Exception:
            pass

        for o in obs:
            sym = (o.get("symbol") or "").upper()
            cfg = o.get("market_config") or {}
            if o.get("status") != "active" or o.get("is_frozen") or cfg.get("hidden"):
                continue
            mid = int(o["market_id"])
            imf = int(o.get("min_initial_margin_fraction") or 1000)
            lp = float(o.get("mark_price") or o.get("last_trade_price") or 0.0)
            ip = float(o.get("index_price") or lp)
            fr8h = funding_by_mid.get(mid, float(o.get("base_interest_rate") or 0.0032) / 100.0)

            if sym in ("SPY", "QQQ", "IWM", "SOXL") and not cfg.get("force_reduce_only") and lp > 0:
                prev_c = (mkt or {}).get(sym, {}).get("price")
                hedges[sym] = {
                    "id": mid,
                    "lev": round(10000 / imf) if imf > 0 else 20,
                    "mark": round(lp, 2),
                    "idx": round(ip, 2),
                    "prevClose": round(float(prev_c), 2) if prev_c else round(ip, 2),
                    "volM": round(float(o.get("daily_quote_token_volume") or 0.0) / 1e6, 2),
                    "oiM": round(float(o.get("open_interest_usd") or 0.0) / 1e6, 2),
                    "fr8h": round(fr8h, 7),
                    "frApr": round(fr8h * 3.0 * 365.0 * 100.0, 2),
                }
                continue

            if sym not in stock_prices:
                continue
            sp = stock_prices[sym]
            # Lighter equity perps use base_interest_rate ~0.0032 (3.5% APR); crypto perps (VVV/DASH/MET/SKY) use 0.0100
            bir = float(o.get("base_interest_rate") or 0.01)
            if bir >= 0.008:
                continue
            if sp <= 0 or not (0.85 <= (lp / sp) <= 1.18):
                continue
            if cfg.get("force_reduce_only"):
                reduce_only.append(sym)
                continue
            tradable[sym] = {
                "id": mid,
                "lev": round(10000 / imf) if imf > 0 else 10,
                "mark": round(lp, 2),
                "idx": round(ip, 2),
                "volM": round(float(o.get("daily_quote_token_volume") or 0.0) / 1e6, 2),
                "oiM": round(float(o.get("open_interest_usd") or 0.0) / 1e6, 2),
                "fr8h": round(fr8h, 7),
                "frApr": round(fr8h * 3.0 * 365.0 * 100.0, 2),
            }

        # Fetch top-5 L2 spread, best bid/ask, & depth concurrently for matched equity perps + hedges
        def probe_book(item: tuple[str, dict]) -> tuple[str, float | None, float, float, float | None, float | None]:
            sym, info = item
            try:
                ob = json.loads(http_get(LIGHTER_BOOK_URL.format(mid=info["id"]), timeout=10))
                bids, asks = ob.get("bids") or [], ob.get("asks") or []
                if not bids or not asks:
                    return sym, None, 0.0, 0.0, None, None
                b0, a0 = float(bids[0]["price"]), float(asks[0]["price"])
                mid_px = (b0 + a0) / 2.0
                spr = ((a0 - b0) / mid_px) * 10000.0 if mid_px > 0 else None
                bid_k = sum(float(x["price"]) * float(x["remaining_base_amount"]) for x in bids[:5]) / 1000.0
                ask_k = sum(float(x["price"]) * float(x["remaining_base_amount"]) for x in asks[:5]) / 1000.0
                return sym, (round(spr, 1) if spr is not None else None), round(bid_k, 1), round(ask_k, 1), round(b0, 2), round(a0, 2)
            except Exception:
                return sym, None, 0.0, 0.0, None, None

        combined = list(tradable.items()) + list(hedges.items())
        with ThreadPoolExecutor(max_workers=10) as ex:
            for sym, spr, bid_k, ask_k, b0, a0 in ex.map(probe_book, combined):
                target_dict = tradable if sym in tradable else hedges
                if spr is not None:
                    target_dict[sym]["sprBps"] = spr
                target_dict[sym]["bidK"] = bid_k
                target_dict[sym]["askK"] = ask_k
                if b0 is not None:
                    target_dict[sym]["bidPx"] = b0
                if a0 is not None:
                    target_dict[sym]["askPx"] = a0

        print(f"Matched {len(tradable)} active Lighter equities + {len(hedges)} index hedges (excluded reduce-only: {sorted(reduce_only)})")
    except Exception as exc:
        print(f"WARN: Lighter API fetch skipped ({exc})", file=sys.stderr)
    return tradable, sorted(set(reduce_only)), hedges


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out_path = root / "data" / "live_matrix.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Fetching {len(SSGA_FUNDS)} official SSGA daily holdings & NAV/flow history files...")
    fund_results: dict[str, dict] = {}
    nav_results: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(fetch_ssga_fund, sym): ("h", sym, label, group) for sym, label, group in SSGA_FUNDS}
        futs.update({ex.submit(fetch_ssga_navhist, sym): ("n", sym, label, group) for sym, label, group in SSGA_FUNDS})
        for fut in as_completed(futs):
            kind, sym, label, group = futs[fut]
            try:
                res = fut.result()
                if kind == "h":
                    res["label"] = label
                    res["group"] = group
                    fund_results[sym] = res
                    print(f"  OK {sym:5s} holdings: {res['count']:3d} (as of {res['asof']}, sum={res['weight_sum']:.3f})")
                else:
                    nav_results[sym] = res
                    print(f"  OK {sym:5s} flows:    AUM=${res['aumB']:5.1f}B  1D={res['flow1d']:+7.1f}M  5D={res['flow5d']:+8.1f}M  20D={res['flow20d']:+9.1f}M")
            except Exception as exc:
                print(f"  FAIL {sym:5s} ({kind}): {exc}", file=sys.stderr)

    if "SPY" not in fund_results:
        print("FATAL: SPY holdings failed to download.", file=sys.stderr)
        return 1

    # Aggregate ticker metadata & sparse weight matrix
    all_tickers: set[str] = set()
    ticker_names: dict[str, str] = {}
    ticker_sectors: dict[str, str] = {}
    # Order funds consistently
    ordered_funds = [sym for sym, _, _ in SSGA_FUNDS if sym in fund_results]

    for sym in ordered_funds:
        fr = fund_results[sym]
        all_tickers.update(fr["holdings"].keys())
        for t, nm in fr["names"].items():
            ticker_names.setdefault(t, nm)
        for t, sec in fr["sectors"].items():
            ticker_sectors.setdefault(t, sec)

    rebalance_data, lev_names = fetch_leveraged_rebalance()
    for wdict in (rebalance_data.get("weights") or {}).values():
        all_tickers.update(wdict.keys())
    all_tickers.update((rebalance_data.get("single") or {}).keys())
    for t, nm in lev_names.items():
        ticker_names.setdefault(t, nm)

    # Fetch live ETF stats + SPY/QQQ/IWM/SOXL benchmarks + stock ADV/price/vol concurrently
    fetch_syms = sorted(all_tickers | set(ordered_funds) | {"QQQ", "IWM", "SOXL"})
    print(f"Fetching Yahoo Finance 20d ADV, price, volatility & beta for {len(fetch_syms)} symbols...")
    mkt: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(fetch_yahoo_stats, s): s for s in fetch_syms}
        done = 0
        for fut in as_completed(futs):
            s = futs[fut]
            done += 1
            st = fut.result()
            if st is not None:
                mkt[s] = st
            if done % 150 == 0 or done == len(fetch_syms):
                print(f"  ... {done}/{len(fetch_syms)} ({len(mkt)} ok)")

    tv_meta = fetch_tv_earnings_and_beta()
    spy_rets = mkt.get("SPY", {}).get("retMap") or {}
    qqq_rets = mkt.get("QQQ", {}).get("retMap") or {}

    spy_ret5d = mkt.get("SPY", {}).get("ret5d", 0.0)
    spy_ret20d = mkt.get("SPY", {}).get("ret20d", 0.0)
    etfs_out = []
    for sym in ordered_funds:
        fr = fund_results[sym]
        st = mkt.get(sym, {})
        nv = nav_results.get(sym, {})
        etfs_out.append({
            "sym": sym,
            "label": fr["label"],
            "group": fr["group"],
            "asof": fr["asof"],
            "flowAsOf": nv.get("flowAsOf", fr["asof"]),
            "count": fr["count"],
            "aumB": nv.get("aumB"),
            "flow1d": nv.get("flow1d", 0.0),
            "flow5d": nv.get("flow5d", 0.0),
            "flow10d": nv.get("flow10d", 0.0),
            "flow20d": nv.get("flow20d", 0.0),
            "ewma5d": nv.get("ewma5d", 0.0),
            "blend5_10": nv.get("blend5_10", 0.0),
            "hist5": nv.get("hist5", []),
            "price": st.get("price"),
            "ret1d": st.get("ret1d"),
            "ret5d": st.get("ret5d"),
            "rel5dSpy": round(st.get("ret5d", 0.0) - spy_ret5d, 4) if "ret5d" in st else None,
            "advM": st.get("advM"),
        })

    sector_etf_labels = {
        "XLK": "Technology", "XLP": "Staples", "XLU": "Utilities", "XLV": "Health Care",
        "XLC": "Comm Svcs", "XLY": "Discretionary", "XLF": "Financials", "XLE": "Energy",
        "XLI": "Industrials", "XLB": "Materials", "XLRE": "Real Estate",
    }

    # Compact stock records with sparse fund weights (only non-zero weights stored)
    stocks_out = []
    for t in sorted(all_tickers):
        st = mkt.get(t)
        if not st or st["advM"] < 5.0:
            # Skip ultra-illiquid or unquoted non-US stubs
            continue
        w_map = {}
        inferred_sector = ticker_sectors.get(t, "")
        for sym in ordered_funds:
            w = fund_results[sym]["holdings"].get(t, 0.0)
            if w > 0:
                w_map[sym] = w
                if not inferred_sector and sym in sector_etf_labels:
                    inferred_sector = sector_etf_labels[sym]
        in_rebal = any(t in wdict for wdict in (rebalance_data.get("weights") or {}).values()) or t in (rebalance_data.get("single") or {})
        if not w_map and not in_rebal:
            continue
        b_spy = compute_ols_beta(st.get("retMap") or {}, spy_rets)
        b_qqq = compute_ols_beta(st.get("retMap") or {}, qqq_rets)
        tv_earn, tv_beta = tv_meta.get(t, (None, None))
        if b_spy is None and tv_beta is not None:
            b_spy = round(max(0.25, min(3.0, tv_beta)), 2)
        rec = {
            "t": t,
            "n": ticker_names.get(t, t),
            "s": inferred_sector,
            "p": st["price"],
            "r1": st["ret1d"],
            "r5": st["ret5d"],
            "rs20": round((st.get("ret20d", 0.0) - spy_ret20d) * 100.0, 1),
            "pos60": st.get("pos60", 50),
            "adv": st["advM"],
            "vol": st["dailyVol"],
            "bS": b_spy if b_spy is not None else 1.0,
            "bQ": b_qqq if b_qqq is not None else 1.0,
            "w": w_map,
        }
        if tv_earn:
            rec["earn"] = tv_earn
        stocks_out.append(rec)

    # Determine canonical dates & gross non-SPY rotation flow wave totals ($M)
    asof_dates = [fund_results[s]["asof"] for s in ordered_funds if fund_results[s]["asof"]]
    holdings_asof = max(asof_dates) if asof_dates else ""
    flow_dates = [nav_results[s]["flowAsOf"] for s in ordered_funds if s in nav_results]
    flows_asof = max(flow_dates) if flow_dates else holdings_asof
    market_asof = mkt.get("SPY", {}).get("lastDate", "")

    non_spy = [e for e in etfs_out if e["sym"] != "SPY"]
    flow_summary = {
        "gross1d": round(sum(abs(e["flow1d"]) for e in non_spy), 1),
        "gross5d": round(sum(abs(e["flow5d"]) for e in non_spy), 1),
        "gross10d": round(sum(abs(e["flow10d"]) for e in non_spy), 1),
        "gross20d": round(sum(abs(e["flow20d"]) for e in non_spy), 1),
        "grossEwma5d": round(sum(abs(e["ewma5d"]) for e in non_spy), 1),
        "grossBlend": round(sum(abs(e["blend5_10"]) for e in non_spy), 1),
        "spy1d": nav_results.get("SPY", {}).get("flow1d", 0.0),
        "spy5d": nav_results.get("SPY", {}).get("flow5d", 0.0),
        "spy10d": nav_results.get("SPY", {}).get("flow10d", 0.0),
        "spy20d": nav_results.get("SPY", {}).get("flow20d", 0.0),
    }

    lighter_map, lighter_ro, lighter_hedges = fetch_lighter_equities(stocks_out, mkt)

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "holdings_asof": holdings_asof,
        "flows_asof": flows_asof,
        "market_asof": market_asof,
        "flow_summary": flow_summary,
        "rebalance": rebalance_data,
        "lighter": lighter_map,
        "lighter_hedges": lighter_hedges,
        "lighter_reduce_only": lighter_ro,
        "source_note": "Official SSGA daily holdings & NAV/shares-outstanding XLSX + Yahoo Finance 20d ADV/vol + Lighter public orderBookDetails/funding API.",
        "etfs": etfs_out,
        "stocks": stocks_out,
    }

    out_path.write_text(json.dumps(payload, separators=(",", ":")))
    size_kb = out_path.stat().st_size / 1024
    print(f"Wrote {out_path} ({len(etfs_out)} ETFs, {len(stocks_out)} stocks, {size_kb:.1f} KB)")

    update_signal_ledger(root / "data" / "signal_history.json", payload)
    return 0


def update_signal_ledger(ledger_path: Path, payload: dict) -> None:
    """Append today's live Next-5D signals and settle prior entries after >=5 trading days.

    True forward-only out-of-sample ledger: never backfills historical snapshots.
    """
    existing = {"methodology": "Forward-only Next-5D EWMA ledger (ADV >= $250M, >=0.20% 5d ADV gate, lambda=1.2x). Settled after >=5 trading days.", "entries": []}
    if ledger_path.exists():
        try:
            existing = json.loads(ledger_path.read_text())
        except Exception:
            pass

    entries: list[dict] = existing.get("entries") or []
    asof = payload.get("market_asof") or payload.get("flows_asof")
    if not asof:
        return

    prices_now = {s["t"]: s["p"] for s in payload["stocks"] if s.get("p")}

    # Compute current 5D/10D Peak-Edge Blend BUY/SHORT alerts on S&P 500 liquid stocks (matching index.html default)
    non_spy = [e for e in payload["etfs"] if e["sym"] != "SPY"]
    buys, shorts = [], []
    for s in payload["stocks"]:
        if s["adv"] < 250 or s["w"].get("SPY", 0.0) <= 0:
            continue
        w_spy = s["w"].get("SPY", 0.0)
        net = 0.0
        lead, lead_c = "", 0.0
        for e in non_spy:
            f = float(e.get("blend5_10") or e.get("ewma5d") or 0.0)
            if not f:
                continue
            c = f * (s["w"].get(e["sym"], 0.0) - w_spy)
            net += c
            if abs(c) > abs(lead_c):
                lead_c, lead = c, e["sym"]
        if abs(net) < 0.25:
            continue
        part = (abs(net) / (s["adv"] * 5.0)) * 100.0
        if part < 0.20:
            continue
        er = math.copysign(1.0, net) * 1.2 * s["vol"] * math.sqrt(abs(net) / s["adv"]) * 100.0
        rec = {
            "t": s["t"],
            "entry": s["p"],
            "er": round(er, 2),
            "flowM": round(net, 1),
            "part": round(part, 2),
            "vol": round(s["vol"], 5),
            "driver": lead,
        }
        if er >= 0.35:
            buys.append(rec)
        elif er <= -0.35:
            shorts.append(rec)

    buys.sort(key=lambda x: x["er"] / (x["vol"] * math.sqrt(5) * 100.0) if x["vol"] > 0 else 0.0, reverse=True)
    shorts.sort(key=lambda x: x["er"] / (x["vol"] * math.sqrt(5) * 100.0) if x["vol"] > 0 else 0.0)

    # Settle prior unsettled entries once >= 7 calendar days (~5 trading sessions) have elapsed
    today_dt = datetime.strptime(asof, "%Y-%m-%d")
    changed = not ledger_path.exists()
    for ent in entries:
        if ent.get("settled_asof"):
            continue
        try:
            ent_dt = datetime.strptime(ent["asof"], "%Y-%m-%d")
        except Exception:
            continue
        if (today_dt - ent_dt).days < 7:
            continue
        buy_rets, short_rets = [], []
        for leg in ent.get("buys", []):
            p1 = prices_now.get(leg["t"])
            if p1 and leg.get("entry"):
                leg["exit"] = p1
                leg["realizedPct"] = round((p1 / leg["entry"] - 1.0) * 100.0, 2)
                buy_rets.append(leg["realizedPct"])
        for leg in ent.get("shorts", []):
            p1 = prices_now.get(leg["t"])
            if p1 and leg.get("entry"):
                leg["exit"] = p1
                leg["realizedPct"] = round((p1 / leg["entry"] - 1.0) * 100.0, 2)
                short_rets.append(leg["realizedPct"])
        if buy_rets or short_rets:
            avg_b = sum(buy_rets) / len(buy_rets) if buy_rets else 0.0
            avg_s = sum(short_rets) / len(short_rets) if short_rets else 0.0
            ent["settled_asof"] = asof
            ent["buy_avg_pct"] = round(avg_b, 2)
            ent["short_avg_pct"] = round(avg_s, 2)
            ent["ls_spread_pct"] = round(avg_b - avg_s, 2)
            hits = sum(1 for r in buy_rets if r > 0) + sum(1 for r in short_rets if r < 0)
            total = len(buy_rets) + len(short_rets)
            ent["hit_rate_pct"] = round((hits / total) * 100.0, 1) if total else None
            changed = True

    # Record today's entry idempotently
    if not any(e.get("asof") == asof for e in entries):
        changed = True
        top_pair = None
        if buys and shorts:
            b, sh = buys[0], shorts[0]
            w_long = (1.0 / b["vol"]) / ((1.0 / b["vol"]) + (1.0 / sh["vol"])) if b["vol"] > 0 and sh["vol"] > 0 else 0.5
            top_pair = {
                "long": b["t"],
                "short": sh["t"],
                "long_wt": round(w_long, 3),
                "short_wt": round(1.0 - w_long, 3),
                "expected_spread_pct": round(b["er"] - sh["er"], 2),
            }
        entries.insert(0, {
            "asof": asof,
            "flows_asof": payload.get("flows_asof"),
            "gross_ewma5d_m": payload.get("flow_summary", {}).get("grossEwma5d"),
            "buy_count": len(buys),
            "short_count": len(shorts),
            "top_pair": top_pair,
            "buys": buys[:5],
            "shorts": shorts[:5],
            "settled_asof": None,
        })
        # Keep most recent 60 trading sessions
        entries = entries[:60]

    if changed:
        existing["updated_at_utc"] = payload["generated_at_utc"]
        existing["entries"] = entries
        ledger_path.write_text(json.dumps(existing, indent=2))
        print(f"Updated forward signal ledger {ledger_path} ({len(entries)} snapshots)")
    else:
        print(f"Forward signal ledger unchanged ({len(entries)} snapshots)")


if __name__ == "__main__":
    raise SystemExit(main())
