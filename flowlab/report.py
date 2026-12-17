"""Self-contained evidence dashboard with source and staleness disclosures."""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd


STYLE = """
:root{color-scheme:dark;--bg:#0a111a;--panel:#121e2b;--line:#25384a;--soft:#889cac;--white:#eef4f8;--up:#58d2ad;--down:#ff9279;--gold:#e9ca78}
*{box-sizing:border-box}body{font:14px/1.52 ui-sans-serif,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:var(--bg);color:var(--white);margin:0}
main{max-width:1270px;margin:0 auto;padding:48px 25px 80px}.eyebrow{font-size:11px;letter-spacing:2.7px;color:var(--up);font-weight:700;text-transform:uppercase}
h1{font-size:clamp(31px,5vw,62px);line-height:1.07;letter-spacing:-2px;margin:12px 0 18px;font-weight:750}h2{font-size:21px;letter-spacing:-.5px;margin:0}
.lead{max-width:930px;color:#a8bac9;font-size:17px;line-height:1.65}.muted{color:var(--soft)}a{color:#7ccef9}strong{font-weight:650}
.badges{display:flex;flex-wrap:wrap;gap:10px;margin:24px 0 32px}.pill{border:1px solid var(--line);padding:7px 12px;border-radius:999px;font-size:12px;letter-spacing:.2px}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:26px 0 36px}.metric{border:1px solid var(--line);background:var(--panel);padding:22px;border-radius:13px}
.metric .val{font-size:28px;font-weight:700;letter-spacing:-.7px;margin:10px 0 6px}.metric small{color:var(--soft)}
section{margin-top:30px;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:var(--panel)}.sec-head{padding:23px 24px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.sec-body{padding:25px}.controls{display:flex;gap:8px;flex-wrap:wrap}button{cursor:pointer;border:1px solid #31495a;background:#162638;color:#c4d5e2;border-radius:8px;padding:8px 13px;font-weight:600}
button.active{border-color:var(--up);background:#17372f;color:var(--up)}.table-scroller{overflow:auto}table{width:100%;border-collapse:collapse;min-width:750px}
th{font-size:11px;text-align:right;color:#8096a8;padding:15px 18px;text-transform:uppercase;letter-spacing:1px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}td{padding:14px 18px;text-align:right;border-bottom:1px solid #20303d;font-variant-numeric:tabular-nums}tr:last-child td{border:0}
.symbol{font-weight:800;font-size:16px;letter-spacing:.3px}.name{display:block;font-size:12px;color:var(--soft);font-weight:400}.up{color:var(--up)}.down{color:var(--down)}
.barwrap{display:flex;align-items:center;gap:12px;justify-content:flex-end}.bartrack{width:110px;height:7px;background:#293745;border-radius:9px;overflow:hidden}.barfill{height:100%;border-radius:9px}
.note{padding:17px 22px;background:#152938;border-left:3px solid var(--gold);margin:20px 0;color:#d3e2ec;line-height:1.65}.explain{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}.explain div{padding:15px;background:#172635;border-radius:8px}
footer{margin-top:44px;padding-top:18px;border-top:1px solid var(--line);font-size:12px;color:var(--soft)}
@media(max-width:850px){.grid{grid-template-columns:repeat(2,1fr)}.explain{grid-template-columns:1fr}}@media(max-width:490px){main{padding:29px 14px}.grid{grid-template-columns:1fr 1fr}.metric{padding:14px}.metric .val{font-size:22px}.sec-body{padding:15px}}
"""


def base_html(title: str, main: str, script: str = "") -> str:
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' "
            "content='width=device-width,initial-scale=1'><title>" + html.escape(title) +
            "</title><style>" + STYLE + "</style></head><body><main>" + main +
            "</main><script>" + script + "</script></body></html>")


def fmt_millions(n) -> str:
    if pd.isna(n):
        return "—"
    return f"{'+' if n > 0 else '−' if n < 0 else ''}${abs(n)/1e6:,.1f}M"


def observed_report(observed: pd.DataFrame, path: Path) -> None:
    req = {"ticker", "name", "date", "net_value_usd", "net_value_beyond_growth_usd"}
    if not req.issubset(observed.columns):
        raise ValueError(f"Observed flow file must include {req}")
    if observed.date.nunique() != 1:
        raise ValueError("Only a single disclosure date per observational report")
    asof = str(observed.date.iloc[0]); count = len(observed)
    discrepancy = int((observed.net_value_usd * observed.net_value_beyond_growth_usd < 0).sum())
    mega = observed[observed.ticker.isin(["AAPL", "MSFT", "NVDA", "AVGO", "AMZN", "META", "GOOGL", "GOOG"])]
    mega_out = int(mega.net_value_beyond_growth_usd.lt(0).sum())
    source = "https://tickerinside.com/api/v1/flows.json"
    rows = observed.fillna(value={"name": ""}).to_dict(orient="records")
    content = f"""
    <div class='eyebrow'>FLOW PRESSURE LAB / MARKET STRUCTURE RESEARCH / 01</div>
    <h1>The ETF flow illusion.</h1>
    <p class='lead'>A fund can report more shares of a stock while its managers are effectively <strong>reducing that stock relative to fund growth</strong>. This page visualizes verified issuer-derived figures, not predicted flows or trades.</p>
    <div class='badges'><span class='pill'>OBSERVED: {html.escape(asof)} CLOSE</span><span class='pill'>PROVIDER: TICKERINSIDE</span><span class='pill'>NO ADV / NO MODEL ALPHA</span></div>
    <div class='grid'>
      <div class='metric'><small>Stocks in this selected snapshot</small><div class='val'>{count}</div><small>Not the complete U.S. market</small></div>
      <div class='metric'><small>Sign flips after growth adjustment</small><div class='val'>{discrepancy}</div><small>Accumulation ≠ allocation</small></div>
      <div class='metric'><small>Megacaps with negative residual</small><div class='val'>{mega_out}/{len(mega)}</div><small>Within displayed mega-cap names</small></div>
      <div class='metric'><small>Issuer coverage in source</small><div class='val'>460 funds</div><small>~$5.28T of reported net assets</small></div>
    </div>
    <section><div class='sec-head'><div><h2>What the ETFs actually reported</h2><span class='muted'>Click sorting modes; totals are over selected securities only</span></div>
      <div class='controls'><button id='sort_residual' class='active'>Growth-adjusted</button><button id='sort_raw'>Raw change</button><button id='sort_diverge'>Largest gap</button></div></div>
      <div class='table-scroller'><table><thead><tr><th>Security</th><th>Raw ETF holding change</th><th>Beyond fund growth</th><th>Residual direction</th></tr></thead><tbody id='flow-body'></tbody></table></div>
      <div class='sec-body'><div class='note'><strong>Read this correctly:</strong> growth-adjusted residual does not equal an ETF investor redemption. It may reflect constituent reweighting, index events, corporate actions or the provider's estimation methodology. Neither column establishes the next day's price direction.</div></div>
    </section>
    <section><div class='sec-head'><h2>Signal construction and what remains missing</h2></div><div class='sec-body'><div class='explain'>
      <div><div class='eyebrow'>01 / Observe</div><h2>Δ ETF share count × NAV</h2><p class='muted'>Primary creations/redemptions are observable where the issuer publishes daily shares outstanding.</p></div>
      <div><div class='eyebrow'>02 / Forecast</div><h2>Expected fund demand</h2><p class='muted'>The included code forecasts future creations from historical flows, not from this one-day table.</p></div>
      <div><div class='eyebrow'>03 / Transmit</div><h2>$/20-day dollar ADV</h2><p class='muted'>A stock pressure score requires independently sourced, dated stock prices and volume.</p></div>
    </div></div></section>
    <footer><p>Attribution: <a href='{source}'>TickerInside ETF flows, November 3, 2026</a> (<a href='https://tickerinside.com/legal/#history'>history terms</a>). The small hand-selected extract here is for analysis, not a republished archive. Provider says its data cover iShares, SPDR and Global X funds. Issuer data can arrive late and change. Source figures are not independently audited. Built for research, not investment recommendations.</p></footer>
    """
    js = "const rows=" + json.dumps(rows, ensure_ascii=True).replace("<", "\\u003c") + ";" + r"""
    let mode='residual';const body=document.getElementById('flow-body');
    const money=n=>n===null||n===undefined?'—':(n<0?'−':n>0?'+':'')+'$'+(Math.abs(n)/1e6).toFixed(1)+'M';
    const text=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const style=n=>n<0?'down':'up';
    const key=r=>mode==='raw'?Math.abs(r.net_value_usd):mode==='diverge'?Math.abs(r.net_value_usd-r.net_value_beyond_growth_usd):Math.abs(r.net_value_beyond_growth_usd);
    function draw(){let sorted=rows.slice().sort((a,b)=>key(b)-key(a));const mx=Math.max(...rows.map(r=>Math.abs(r.net_value_beyond_growth_usd||0)),1);
      body.innerHTML=sorted.map(r=>{let f=r.net_value_beyond_growth_usd,raw=r.net_value_usd;
        let width=Math.min(100,Math.abs(f||0)/mx*100),cls=style(f||0);
        return `<tr><td><span class="symbol">${text(r.ticker)}</span><span class="name">${text(r.name)}</span></td><td class="${style(raw||0)}">${money(raw)}</td><td class="${cls}">${money(f)}</td><td><span class="barwrap"><span class="${cls}">${f>=0?'Addition':'Reduction'}</span><span class="bartrack"><span class="barfill" style="display:block;width:${width}%;background:var(--${f<0?'down':'up'})"></span></span></span></td></tr>`}).join('');
      ['residual','raw','diverge'].forEach(m=>document.getElementById('sort_'+m).classList.toggle('active',m===mode));}
    ['residual','raw','diverge'].forEach(m=>document.getElementById('sort_'+m).addEventListener('click',()=>{mode=m;draw()}));draw();
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(base_html("ETF Flow Illusion | Flow Pressure Lab", content, js), encoding="utf-8")


def signal_report(signal: pd.DataFrame, diagnostics: dict, path: Path, portfolio: pd.DataFrame | None = None,
                  portfolio_info: dict | None = None) -> None:
    usable = signal[signal.score.notna()].sort_values("score", ascending=False).copy()
    scored = len(usable)
    weight = diagnostics["benchmark_weight_with_scores"] * 100
    explain = "No optimized portfolio: incomplete benchmark flow/price coverage. This is deliberate." if portfolio is None else f"Research portfolio active share: {portfolio_info['active_share']*100:.2f}%. Tracking error: {portfolio_info['tracking_error_status']}."
    tr = "".join(f"<tr><td><span class='symbol'>{html.escape(str(r.ticker))}</span></td><td>{r.weight*100:.2f}%</td><td>{fmt_millions(r.forecast_demand_usd)}</td><td>{r.adv20_usd/1e6:,.1f}M</td><td class='{('up' if r.score>=0 else 'down')}'>{r.score*100:.3f}%</td></tr>"
                 for r in usable.itertuples())
    markup = f"""
    <div class='eyebrow'>FLOW PRESSURE LAB / FORECAST / NOT VERIFIED ALPHA</div><h1>Demand meets liquidity.</h1>
    <p class='lead'>Estimated future ETF creations, distributed over published constituent weights and normalized by actual stock-dollar trading volume. Signal is one narrow source of demand; it is not a return forecast.</p>
    <div class='badges'><span class='pill'>MODEL AS OF {html.escape(diagnostics['asof'])}</span><span class='pill'>FUND DATA LAGGED</span><span class='pill'>PIT RESEARCH</span></div>
    <div class='grid'><div class='metric'><small>Funds modeled</small><div class='val'>{len(diagnostics['funds_used'])}</div></div>
    <div class='metric'><small>Benchmarked names</small><div class='val'>{diagnostics['stocks_in_benchmark']}</div></div>
    <div class='metric'><small>Names scored</small><div class='val'>{scored}</div></div>
    <div class='metric'><small>Weight with valid signal</small><div class='val'>{weight:.1f}%</div></div></div>
    <section><div class='sec-head'><h2>Forecast pressure / dollar ADV</h2></div><div class='table-scroller'><table><thead><tr><th>Stock</th><th>Benchmark wt</th><th>Forecast demand</th><th>ADV20</th><th>Pressure</th></tr></thead><tbody>{tr}</tbody></table></div></section>
    <section><div class='sec-head'><h2>Model integrity</h2></div><div class='sec-body'><div class='note'>{html.escape(explain)}</div><p class='muted'>Unmodeled sources: {html.escape(', '.join(diagnostics['not_modeled']))}. Forecasts are a 5-observation EWMA baseline. All prices and fund observations carry real as-of dates. No externally verified alpha or empirical market-impact calibration.</p></div></section>
    <footer>Signal numbers are research estimates, not third-party performance. Input files, vendor attribution, units, trade lag, and portfolio constraints are documented in README.md.</footer>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(base_html("Research Signal | Flow Pressure Lab", markup), encoding="utf-8")


def attribution_report(attributed: pd.DataFrame, summary: dict, path: Path) -> None:
    """Interactive issuer-derived observation comparison, not a market return chart."""
    raw_rows = attributed[["ticker", "name", "net_value_usd", "net_value_beyond_growth_usd",
                           "growth_component_usd", "growth_masked_reduction"]].to_dict("records")
    content = f"""
    <div class='eyebrow'>FLOW PRESSURE LAB / OBSERVED RECONCILIATION / 02</div>
    <h1>Value up on the surface.<br><span style='color:var(--down)'>Relative weight down.</span></h1>
    <p class='lead'>ETF holdings changes can be positive while growth-adjusted allocation changes are negative. This is the difference between absolute ownership and relative commitment.</p>
    <div class='badges'><span class='pill'>AS OF {html.escape(summary['observation_date'])}</span>
      <span class='pill'>13 SELECTED NAMES ONLY</span><span class='pill'>NO PRICE / ADV / RETURN FORECAST</span></div>
    <div class='grid'>
      <div class='metric'><small>Selected securities</small><div class='val'>{summary['rows']}</div><small>Nonrepresentative slice</small></div>
      <div class='metric'><small>Sign reversals</small><div class='val'>{summary['raw_vs_relative_sign_reversals']}</div><small>Raw versus adjusted</small></div>
      <div class='metric'><small>Raw increases, negative residuals</small><div class='val'>{summary['raw_increase_relative_decrease_count']}</div><small>All identified reversals</small></div>
      <div class='metric'><small>Growth component, selected</small><div class='val'>{fmt_millions(summary['selected_growth_component_usd'])}</div><small>Difference, not investor subscriptions</small></div>
    </div>
    <section><div class='sec-head'><div><h2>One security, three different measurements</h2>
      <span class='muted'>Choose a subset to inspect the decomposition</span></div>
      <div class='controls'><button class='active' id='attr-all'>All names</button><button id='attr-hidden'>Hidden reductions</button><button id='attr-positive'>Positive adjusted</button></div></div>
      <div class='table-scroller'><table>
        <thead><tr><th>Security</th><th>Raw holdings Δ</th><th>Beyond growth</th><th>Growth component</th></tr></thead>
        <tbody id='attr-body'></tbody></table></div>
      <div class='sec-body'><div class='note'>Arithmetic identity: raw holding value change = growth-adjusted residual + growth component. The residual is the provider's estimate, not a verified investor trade or net short. Growth-adjusted holdings changes can also reflect index reconstitution, corporate actions and estimation methods.</div></div>
    </section>
    <section><div class='sec-head'><h2>Research implications</h2></div>
      <div class='sec-body'><div class='explain'>
      <div><div class='eyebrow'>01 / Allocation effect</div><h2>ΔFund size ≠ manager preference</h2><p class='muted'>Separate the proportional share increase from relative reallocation.</p></div>
      <div><div class='eyebrow'>02 / Counterparty</div><h2>Demand ≠ price impact</h2><p class='muted'>AP inventory, share issuance and discretionary sellers may absorb index exposure.</p></div>
      <div><div class='eyebrow'>03 / Alpha test</div><h2>Ex ante surprise matters</h2><p class='muted'>Test predicted changes against returns after publication and after costs, not contemporaneous price moves.</p></div>
      </div></div></section>
    <footer>Source: <a href='https://tickerinside.com/api/v1/flows.json'>TickerInside</a>, issuer-derived observation extract dated November 3, 2026. <a href='https://tickerinside.com/legal/#history'>Provider history terms</a>. The sample is not comprehensive, contemporaneous stock liquidity is unavailable and no investment recommendation is implied.</footer>
    """
    js = "const attributionRows=" + json.dumps(raw_rows, ensure_ascii=True).replace("<", "\\u003c") + ";" + r"""
    let show='all';
    const cash=n=>(n>0?'+':n<0?'−':'')+'$'+(Math.abs(n)/1e6).toFixed(1)+'M';
    const safe=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const signed=n=>n>=0?'up':'down';
    function redraw(){let rows=attributionRows.filter(r=>show==='all'||(show==='hidden'&&r.growth_masked_reduction)||(show==='positive'&&r.net_value_beyond_growth_usd>0));
      const cols=['net_value_usd','net_value_beyond_growth_usd','growth_component_usd'];
      document.getElementById('attr-body').innerHTML=rows.map(r=>'<tr><td><span class="symbol">'+safe(r.ticker)+'</span><span class="name">'+safe(r.name)+'</span></td>'+cols.map(col=>'<td class="'+signed(r[col])+'">'+cash(r[col])+'</td>').join('')+'</tr>').join('');
      for(const name of ['all','hidden','positive'])document.getElementById('attr-'+name).classList.toggle('active',name===show);
    }
    for(const name of ['all','hidden','positive'])document.getElementById('attr-'+name).addEventListener('click',()=>{show=name;redraw()});
    redraw();
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(base_html("ETF Growth vs Reallocation | Flow Pressure Lab", content, js), encoding="utf-8")
