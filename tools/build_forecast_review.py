"""Build an offline forecast review from the published holdout CSVs (no retraining)."""
import argparse
import html
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "Previous-week same-weekday baseline"


def build_data(root):
    preds = pd.read_csv(root / "Model/test_predictions.csv", parse_dates=["Date"])
    metrics = pd.read_csv(root / "Model/model_performance.csv")
    required = ["Date", "Store", "Open", "Actual", "Predicted"]
    if preds[required].isna().any().any() or preds.duplicated(["Date", "Store"]).any():
        raise ValueError("Expected complete data and one prediction per store and date.")
    if not preds["Open"].isin([0, 1]).all():
        raise ValueError("Open must be 0 or 1.")
    if not metrics["Model"].eq(BASELINE).sum() == 1:
        raise ValueError("Expected a single previous-week baseline.")
    best = metrics.loc[metrics["Model"].ne(BASELINE)].sort_values(["Open_Day_MAE", "MAE"]).iloc[0]
    base = float(metrics.loc[metrics["Model"].eq(BASELINE), "Open_Day_MAE"].iloc[0])
    if base <= 0:
        raise ValueError("Baseline MAE must be positive.")
    opened = preds.loc[preds["Open"].eq(1)].copy()
    if opened.empty:
        raise ValueError("No open-day holdout predictions.")
    opened["Error"] = opened["Predicted"] - opened["Actual"]
    opened["AbsoluteError"] = opened["Error"].abs()
    opened["Month"] = opened["Date"].dt.strftime("%Y-%m")
    # Keep counts and error sums so the browser can aggregate with the correct weights.
    grouped = opened.groupby(["Month", "Store"]).agg(
        N=("Error", "size"), Absolute=("AbsoluteError", "sum"), Signed=("Error", "sum")
    ).reset_index()
    grouped[["Absolute", "Signed"]] = grouped[["Absolute", "Signed"]].round(6)
    return {
        "model": str(best["Model"]),
        "matchedModelMAE": float(best["Open_Day_MAE"]),
        "matchedBaselineMAE": base,
        "improvement": (1 - float(best["Open_Day_MAE"]) / base) * 100,
        "dates": [str(preds["Date"].min().date()), str(preds["Date"].max().date())],
        "allRows": len(preds), "openRows": len(opened),
        "openMAE": float(opened["AbsoluteError"].mean()),
        "openBias": float(opened["Error"].mean()),
        "monthlyStore": grouped.values.tolist(),
        "scorecard": metrics[["Model", "MAE", "RMSE", "R2", "Open_Day_MAE"]].values.tolist(),
    }


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rossmann | Forecast Review</title>
<style>
:root{color-scheme:light;--ink:#172b39;--muted:#425767;--accent:#006451;--line:#d2e4dd;--card:#fff}
*{box-sizing:border-box}body{margin:0;background:#f1f7f5;color:var(--ink);font:16px/1.5 system-ui,sans-serif}main{max-width:1080px;margin:auto;padding:35px 22px 50px}h1,h2,p{margin-top:0}h1{font-size:clamp(2rem,6vw,3.4rem);line-height:1.05;margin-bottom:.45em}h2{font-size:1.35rem}a{color:var(--accent)}.eyebrow{color:var(--accent);font-weight:750;letter-spacing:.1em;text-transform:uppercase;font-size:.8rem}.muted{color:var(--muted)}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:20px 0}.card,section{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:17px 19px}.card strong{display:block;font-size:1.48rem}section{margin-top:18px}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left;font-variant-numeric:tabular-nums;min-width:460px}td,th{padding:8px 10px;border-bottom:1px solid var(--line)}thead{color:var(--accent)}td:not(:first-child),th:not(:first-child){text-align:right}.bar{height:8px;background:#76c2af;border-radius:5px}.filters{display:flex;gap:16px;flex-wrap:wrap;margin-bottom:15px}label{display:flex;flex-direction:column;gap:4px}select,input{font:inherit;padding:6px 9px;color:var(--ink);background:#fff;border:1px solid #83a59c;border-radius:6px;max-width:100%}.test{margin-top:20px}
</style>
<main>
<p class="eyebrow">Retail forecasting · Project case study</p>
<h1>Where does the sales forecast miss?</h1>
<p id="intro" class="muted"></p>
<h2>Model comparison: matched historical holdout</h2>
<div class="cards" id="cards"></div>
<p class="muted">The baseline uses the same store’s sales seven days earlier. Published model comparisons only include dates and stores where that baseline was available. The breakdown below uses all exported open days, so its headline error can differ slightly.</p>
<section><h2>Compare models on the same dates</h2><div class="scroll"><table><thead><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>R²</th><th>Open-day MAE</th></tr></thead><tbody id="scores"></tbody></table></div></section>
<section><h2>Open-day errors by month</h2><p class="muted">MAE is the average size of a miss. Bias is predicted minus actual sales; a positive number indicates overprediction.</p>
<div class="scroll"><table><thead><tr><th>Month</th><th>Rows</th><th>MAE</th><th>Bias</th><th>MAE scale</th></tr></thead><tbody id="months"></tbody></table></div></section>
<section><h2>Which stores warrant a closer look?</h2>
<div class="filters"><label>Month<select id="month"><option value="">All months</option></select></label><label>Minimum open days<select id="min"><option>10</option><option selected>20</option><option>50</option><option>100</option></select></label></div>
<p id="summary" aria-live="polite" class="muted"></p>
<div class="scroll"><table><thead><tr><th>Store ID</th><th>Open days</th><th>MAE</th><th>Bias</th></tr></thead><tbody id="stores"></tbody></table></div></section>
<p class="muted test">Historical holdout diagnostics, not live forecasts. The model assumes store schedule, promotions and holidays are known at forecast time. Source: <a href="https://github.com/UtsavThakur0208/Rossmann-Sales-Forecasting-and-Analytics">project repository</a>.</p>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);
const $=id=>document.getElementById(id);
const integer=new Intl.NumberFormat('en-IN',{maximumFractionDigits:0});
const decimal=new Intl.NumberFormat('en-IN',{minimumFractionDigits:1,maximumFractionDigits:1});
const fmt=n=>decimal.format(n);
const tr=(target,values)=>{const r=target.insertRow();values.forEach((v,i)=>{const c=r.insertCell();if(v instanceof HTMLElement)c.append(v);else c.textContent=v;});};
const group=(rows,key)=>{const m=new Map();for(const r of rows){const k=r[key], v=m.get(k)||[0,0,0];for(let i=0;i<3;i++)v[i]+=r[i+2];m.set(k,v);}return [...m];};
$('intro').textContent=D.model+' sales predictions for '+D.dates.join(' to ')+' · '+integer.format(D.allRows)+' held-out store-days.';
for (const [label,value] of [['Lower open-day MAE',fmt(D.improvement)+'%'],['Model open-day MAE',fmt(D.matchedModelMAE)],['Baseline open-day MAE',fmt(D.matchedBaselineMAE)],['Exported open days',integer.format(D.openRows)]]){
 const c=document.createElement('div');c.className='card';c.append(label);const n=document.createElement('strong');n.textContent=value;c.append(n);$('cards').append(c);
}
for(const [name,mae,rmse,r2,open] of D.scorecard)tr($('scores'),[name,fmt(mae),fmt(rmse),r2.toFixed(3),fmt(open)]);
const months=group(D.monthlyStore,0).sort(([a],[b])=>a.localeCompare(b));
const max=Math.max(...months.map(([,v])=>v[1]/v[0]));
for (const [m,[n,a,b]] of months){
 const opt=document.createElement('option');opt.value=m;opt.textContent=m;$('month').append(opt);
 const bar=document.createElement('div');bar.className='bar';bar.setAttribute('aria-hidden','true');bar.style.width=(max?100*a/n/max:0)+'%';
 tr($('months'),[m,integer.format(n),fmt(a/n),fmt(b/n),bar]);
}
function update(){
 const month=$('month').value,min=Number($('min').value);
 const stores=group(D.monthlyStore.filter(r=>!month||r[0]===month),1).filter(([,v])=>v[0]>=min).sort((a,b)=>(b[1][1]/b[1][0])-(a[1][1]/a[1][0])||a[0]-b[0]);
 $('stores').replaceChildren();
 for(const [id,[n,a,b]] of stores.slice(0,12))tr($('stores'),[id,integer.format(n),fmt(a/n),fmt(b/n)]);
 $('summary').textContent=stores.length?'Showing '+Math.min(12,stores.length)+' of '+integer.format(stores.length)+' qualifying stores, ranked by highest MAE.':'No stores meet the selected minimum. Try a lower threshold or choose all months.';
}
$('month').addEventListener('change',update);$('min').addEventListener('change',update);update();
</script></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "DashBoard/Forecast_Review.html")
    args = parser.parse_args()
    data = build_data(ROOT)
    text = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(PAGE.replace("__DATA__", text), encoding="utf-8")
    print(f"{data['openRows']:,} open-day predictions; matched MAE improvement {data['improvement']:.2f}%")
    print(args.output)


if __name__ == "__main__":
    main()
