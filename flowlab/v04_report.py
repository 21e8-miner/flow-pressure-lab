"""Self-contained evidence dashboard using only the bundled dated observations."""

from __future__ import annotations

from html import escape
from pathlib import Path

import pandas as pd


def research_dashboard(observed: pd.DataFrame, output: Path) -> None:
    required = {"date", "ticker", "net_value_usd", "net_value_beyond_growth_usd"}
    if not required.issubset(observed.columns):
        raise ValueError("Observed data lacks required fields")
    if observed.empty or len(observed.date.unique()) != 1:
        raise ValueError("Dashboard requires one strictly dated observation extract")
    observed = observed.copy()
    observed["net_value_usd"] = pd.to_numeric(observed.net_value_usd, errors="raise")
    observed["net_value_beyond_growth_usd"] = pd.to_numeric(observed.net_value_beyond_growth_usd, errors="raise")
    reversals = int(((observed.net_value_usd > 0) & (observed.net_value_beyond_growth_usd < 0)).sum())
    cap = float(max(observed.net_value_usd.abs().max(), observed.net_value_beyond_growth_usd.abs().max()))
    bars = []
    for row in observed.itertuples(index=False):
        raw, adjusted = float(row.net_value_usd), float(row.net_value_beyond_growth_usd)
        def sign_style(x):
            return "pos" if x >= 0 else "neg"
        def money(x):
            return f"{'+' if x >= 0 else '−'}${abs(x)/1e6:,.1f}M"
        label = escape(str(row.ticker))
        bars.append(f'''<article class="stock" data-flip="{str(raw>0 and adjusted<0).lower()}">
<div class="symbol">{label}</div>
<div class="pair"><span class="key">Raw holdings change</span><div class="bar"><i class="{sign_style(raw)}" style="width:{abs(raw)/cap*100:.4f}%"></i></div><span class="value">{money(raw)}</span></div>
<div class="pair"><span class="key">Beyond fund growth</span><div class="bar"><i class="{sign_style(adjusted)}" style="width:{abs(adjusted)/cap*100:.4f}%"></i></div><span class="value">{money(adjusted)}</span></div>
</article>''')
    content = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Flow Pressure Lab v0.4 · Evidence Dashboard</title>
<style>
:root{--bg:#0c1420;--card:#152234;--text:#edf3fa;--muted:#9fb0c2;--border:#2a3c52;--green:#50c6a6;--red:#fa8b96;--accent:#83bdf4}*{box-sizing:border-box}body{font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--text);margin:0}.wrap{max-width:1140px;margin:0 auto;padding:34px 24px 64px}.eyebrow{color:var(--accent);font-weight:700;font-size:11px;letter-spacing:2.3px}h1{font-size:clamp(28px,5vw,48px);line-height:1.08;letter-spacing:-1.6px;margin:10px 0}h2{font-size:21px;margin:0 0 11px}h3{font-size:16px;margin:14px 0 4px}p{margin:0 0 14px;color:var(--muted)}.lead{font-size:17px;max-width:790px;margin-bottom:27px}.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.metric{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:18px}.big{font-size:31px;font-weight:750;letter-spacing:-1px}.sub{font-size:12px;color:var(--muted)}nav{display:flex;gap:8px;margin:27px 0 18px;flex-wrap:wrap}button{border:1px solid var(--border);background:#172538;color:var(--text);border-radius:9px;padding:9px 14px;font:inherit;cursor:pointer}button[aria-selected="true"]{border-color:var(--accent);background:#243951}.panel{display:none}.panel.active{display:block}.panelgrid{display:grid;grid-template-columns:1.6fr 1fr;gap:16px}.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:22px;margin-bottom:16px}.stock{display:grid;grid-template-columns:86px 1fr;gap:12px;border-bottom:1px solid var(--border);padding:15px 0}.stock:last-child{border:0}.symbol{font-weight:750}.pair{display:grid;grid-template-columns:142px 1fr 100px;align-items:center;gap:10px;margin:1px 0}.key{font-size:12px;color:var(--muted)}.bar{height:7px;background:#243348;border-radius:6px;overflow:hidden}.bar i{height:100%;display:block;border-radius:6px}.pos{background:var(--green)}.neg{background:var(--red)}.value{text-align:right;font:12px ui-monospace,monospace;white-space:nowrap}.small{font-size:12px}.rowline{border-bottom:1px solid var(--border);padding:12px 0}.status{font-size:12px;border:1px solid var(--border);border-radius:99px;padding:3px 9px;display:inline-block;color:var(--muted)}table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:11px;border-bottom:1px solid var(--border);vertical-align:top;font-size:13px}th{color:var(--muted);font-weight:600}a{color:var(--accent)}.footer{font-size:11px;color:var(--muted);padding-top:25px}@media(max-width:850px){.metrics{grid-template-columns:repeat(2,1fr)}.panelgrid{grid-template-columns:1fr}.stock{grid-template-columns:1fr}.pair{grid-template-columns:110px 1fr 90px}.wrap{padding:22px 15px}}
</style></head><body><main class="wrap"><div class="eyebrow">FLOW PRESSURE LAB · V0.4 · EVIDENCE AUDIT</div>
<h1>Forecast the buyer.<br>Test the <em>return.</em></h1><p class="lead">A reverse-engineered research hypothesis based on Mike Green’s Tier1 work. Observed ETF position changes are not live predicted flows, confirmed trades, or validated alpha.</p>
<div class="metrics"><div class="metric"><div class="big">'''+str(len(observed))+'''</div><div class="sub">Selected real issuer-derived stock observations</div></div>
<div class="metric"><div class="big">'''+str(reversals)+'''</div><div class="sub">Raw gains but negative growth-adjusted changes</div></div>
<div class="metric"><div class="big">Verified</div><div class="sub">Software tests, not financial returns</div></div>
<div class="metric"><div class="big">Not established</div><div class="sub">Live investable flow alpha</div></div></div>
<nav aria-label="Research sections"><button aria-selected="true" data-tab="observed">Observed fund changes</button><button aria-selected="false" data-tab="hypotheses">Alpha hypotheses</button><button aria-selected="false" data-tab="gates">Evidence required</button></nav>
<section class="panel active" id="observed"><div class="panelgrid"><div class="card"><h2>November 3, 2026 issuer-derived observations</h2>
<p class="small">Selected names only. Bar scales share the maximum absolute value among these rows, not the entire stock or fund universe.</p>
<button id="toggle-flips" aria-pressed="false">Show only sign reversals</button>
'''+''.join(bars)+'''</div><aside class="card"><h2>What this demonstrates</h2><p>A rising ETF position does not imply positive reallocation beyond the growth of its host funds. Positive gross accumulation is compatible with a negative relative change.</p>
<h3>What it cannot demonstrate</h3><p>It cannot establish real-time issuer creations, trades against counterparties, stock returns, or whether a forecast would outperform momentum and market capitalization.</p>
<h3>Original source</h3><p class="small"><a href="https://tickerinside.com/api/v1/flows.json">TickerInside · issuer-derived ETF holdings</a></p>
<p class="small">These figures were recorded from the original source for the 2026-11-03 report date. The archive’s sample contains thirteen selected symbols and is not a licensed historical flow feed.</p></aside></div></section>
<section class="panel" id="hypotheses"><div class="card"><h2>Tests that must earn their way into the model</h2>
<table><tr><th>Hypothesis</th><th>Reason</th><th>Current empirical status</th></tr>
<tr><td>Flow beyond size and turnover</td><td>Forecast stock demand versus controls for momentum, ADV, market cap, turnover and sector.</td><td><span class="status">Unvalidated</span></td></tr>
<tr><td>Flow × short interest</td><td>Short covering may increase the impact of the next passive dollar.</td><td><span class="status">Optional interaction; no real panel</span></td></tr>
<tr><td>Flow × supply proxy</td><td>Filed outstanding-share changes may measure medium-term responsive share supply.</td><td><span class="status">Disclosure-lagged proxy only</span></td></tr>
<tr><td>Flow × momentum</td><td>Momentum may fail when mechanical demand diverges from historical price trends.</td><td><span class="status">Optional interaction; no real panel</span></td></tr>
<tr><td>After-cost alpha</td><td>Even statistically meaningful signals can be erased by turnover and market impact.</td><td><span class="status">Optimizer implemented; no verified P&amp;L</span></td></tr>
</table></div></section>
<section class="panel" id="gates"><div class="card"><h2>The publication and execution clocks</h2>
<table><tr><th>Input</th><th>Time requirement</th><th>In shipped sample</th></tr>
<tr><td>ETF share creations and holdings</td><td>Official historical observations with actual publication time or conservative release lag</td><td>No continuous panel</td></tr>
<tr><td>Market caps and total returns</td><td>Contemporaneous capitalization and corporate-action/dividend-adjusted closing index</td><td>Not supplied</td></tr>
<tr><td>Reported short-interest positions</td><td>Release/dissemination date, not settlement date</td><td>Not supplied</td></tr>
<tr><td>SEC share-count disclosures</td><td>File date + conservative first usable date</td><td>Adapter provided; no live fetch here</td></tr>
<tr><td>Prediction and market execution</td><td>Signal after close t; enter close t+1; exit close t+2</td><td>Unit tests only</td></tr>
<tr><td>Portfolio risk and costs</td><td>Observed total-return covariance, sector budget, tracking error, dollar ADV</td><td>Optimizer tested; not a return series</td></tr>
</table><p class="small">A date-stamped stock-level alpha panel is the missing ingredient, not another hypothetical market-impact coefficient.</p></div></section>
<div class="footer">Sources: Tier1 website and Excess Returns November 2026 interview; SEC CompanyFacts; Sammon–Shim (RFS 2026); Deng–Sammon (2026 working paper). This dashboard intentionally contains no hypothetical market prices, portfolio performance or current rankings.</div></main>
<script>document.querySelectorAll('nav button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('nav button').forEach(x=>x.setAttribute('aria-selected','false'));document.querySelectorAll('.panel').forEach(x=>x.classList.remove('active'));b.setAttribute('aria-selected','true');document.getElementById(b.dataset.tab).classList.add('active')}));document.getElementById('toggle-flips').addEventListener('click',e=>{const on=e.currentTarget.getAttribute('aria-pressed')==='true';e.currentTarget.setAttribute('aria-pressed',String(!on));e.currentTarget.textContent=on?'Show only sign reversals':'Show all observations';document.querySelectorAll('.stock').forEach(x=>x.hidden=!on&&x.dataset.flip!=='true')});</script></body></html>'''
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
