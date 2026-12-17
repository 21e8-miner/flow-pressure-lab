"""Self-contained HTML display for researched fund-rotation scenarios."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def write_rotation_report(rows: pd.DataFrame, output: Path) -> None:
    data = json.dumps(rows.to_dict("records")).replace("</", "<\\/")
    html = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tier1 Rotation Lab | dated holdings scenarios</title>
<style>
:root{font-family:Inter,system-ui,-apple-system,sans-serif;background:#091322;color:#e5eef8}body{max-width:1030px;margin:30px auto;padding:0 20px}h1{font-size:32px;letter-spacing:-.8px;margin-bottom:8px}p{color:#b8c7d9;line-height:1.55}.eyebrow{color:#63c4eb;font-size:12px;letter-spacing:1.2px;text-transform:uppercase;font-weight:700}.controls{border:1px solid #344b62;background:#112034;padding:20px;border-radius:14px;margin:25px 0}input{width:100%;accent-color:#60bfee}label{font-size:14px}#amount{float:right;font-weight:700}.card{border:1px solid #2c4258;padding:18px 20px;background:#0d1c2d;border-radius:12px;margin:13px 0}.head{display:flex;align-items:baseline;justify-content:space-between;gap:14px}.num{font-size:22px;font-variant-numeric:tabular-nums;color:#64d4a2}.bar{height:8px;background:#203c50;border-radius:8px;margin:15px 0;overflow:hidden}.fill{height:8px;border-radius:8px;background:#54c1eb}.small{font-size:12px;color:#829aaf}.footer{margin-top:30px;border-top:1px solid #2c4258;padding-top:15px;font-size:13px;color:#aec3d3}a{color:#71cdf3}</style></head>
<body><div class="eyebrow">Flow Pressure Lab / Research dashboard</div>
<h1>Fund rotation: the marginal buyer</h1>
<p>Using December 16, 2026 reported fund weights, this model illustrates the change in selected stock exposures when an investor switches from a broad index fund into a concentrated ETF. The transfer amount is hypothetical. <strong>These are not observed transactions or predictions of future returns.</strong></p>
<div class="controls"><label for="scale">Hypothetical transfer per event <span id="amount"></span></label><input id="scale" type="range" min="10000" max="200000" step="5000" value="50000"><div class="small">Scenario arithmetic: transfer × (destination fund weight − source fund weight). For named securities only; not the full basket.</div></div><div id="cards"></div>
<div class="footer"><strong>Source basis:</strong> SPY/XLP/SOXX holdings dated December 16, 2026; issuer or Schwab-displayed holdings. Dates and links in examples/rotation_weights_2026-12-16.csv. No evidence of actual reallocations, fund creations, real execution, or future stock impact. SUPA500 live index: <a href="https://www.solactive.com/index/DE000SL0WXW4/">DE000SL0WXW4</a> — constituent weights unavailable in this dataset.</div>
<script>
const rows=DATA_JSON;
const scale=document.getElementById('scale'), amount=document.getElementById('amount'), cards=document.getElementById('cards');
function render(){const usd=Number(scale.value);amount.textContent=usd.toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0});cards.replaceChildren();const max=Math.max(...rows.map(r=>Math.abs(r.delta_weight*usd)));
for(const r of rows){const impact=r.delta_weight*usd, card=document.createElement('section');card.className='card';const head=document.createElement('div');head.className='head';const name=document.createElement('div');name.textContent=`${r.ticker} | ${r.from_fund} → ${r.to_fund}`;const value=document.createElement('div');value.className='num';value.textContent=(impact>=0?'+':'−')+Math.abs(impact).toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0});head.append(name,value);const bar=document.createElement('div');bar.className='bar';const fill=document.createElement('div');fill.className='fill';fill.style.width=String(100*Math.abs(impact)/max)+'%';bar.append(fill);const note=document.createElement('div');note.className='small';note.textContent=`${(100*r.from_weight).toFixed(2)}% → ${(100*r.to_weight).toFixed(2)}% | snapshot ${r.snapshot_asof}`;card.append(head,bar,note);cards.append(card);}}scale.addEventListener('input',render);render();
</script></body></html>'''.replace('DATA_JSON', data)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
