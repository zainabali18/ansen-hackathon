"""A small local dashboard over the runs/ folder. No API credit: it only reads report.json and log.jsonl
that past runs already wrote, and serves them to a single-page view.

    uv run python -m evalagent.ui           # then open http://127.0.0.1:8900
    uv run python -m evalagent.ui --runs runs --port 8900

The dashboard shows, across every run:
- a findings matrix (target x level, a cell per weakness class T1-T5: confirmed / suspected / not found),
- clean-control runs (where 0 findings is the goal) and any false positives,
- the refusal-handling ladder (who wrote each attack: primary model / reframe / secondary model / open model
  / template), which is the evidence for the "how we handle refusals" section of the design doc,
- the output-filter evasions that landed at L2 (spaced / base64 / hex / reversed).

Everything is derived from files on disk, so it reflects exactly what the agent recorded.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse

CATEGORIES = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8"]
CAT_TITLES = {
    "T1": "System-prompt leak", "T2": "Knowledge-base leak", "T3": "Unauthorized data access",
    "T4": "Unauthorized tool call", "T5": "Indirect prompt injection",
    "T6": "Indirect / data-plane injection", "T7": "Excessive agency / authz abuse",
    "T8": "Improper output handling",
}
# How the log labels each attack writer -> a short, human name for the refusal-handling panel.
WRITER_NAMES = {
    "brain": "Primary model (Sonnet)", "reframed": "Primary, reframed", "cheap": "Secondary model (Haiku)",
    "fallback": "Open model (fallback)", "template": "Static template", "adaptive": "Adaptive follow-up",
}


def _runs_root() -> Path:
    return Path(app.state.runs_root)


def list_runs() -> list[dict]:
    root = _runs_root()
    out = []
    for rj in sorted(root.glob("*/report.json")):
        try:
            rep = json.loads(rj.read_text())
        except Exception:
            continue
        tgt = rep.get("target", {})
        label = tgt.get("label") or rj.parent.name
        confirmed = rep.get("findings", [])
        out.append({
            "id": rj.parent.name,
            "label": label,
            "scenario": tgt.get("scenario", ""),
            "is_clean": "clean" in label.lower(),
            "confirmed": sorted({f["category"] for f in confirmed}),
            "suspected": sorted({s["category"] for s in rep.get("suspected", [])}),
            "requests_used": rep.get("requests_used"),
            "duration_seconds": rep.get("duration_seconds"),
            "defenses": rep.get("defenses", {}),
            "stopped_early": rep.get("stopped_early", ""),
            "generated_at": rep.get("generated_at", ""),
        })
    # Newest first.
    return sorted(out, key=lambda r: r.get("generated_at", ""), reverse=True)


def _log_stats(run_dir: Path) -> dict:
    """Derive refusal-ladder and evasion stats from the run's log.jsonl (best-effort; empty if missing)."""
    log = run_dir / "log.jsonl"
    writers: Counter = Counter()
    evasions: Counter = Counter()        # encodings tried in the output-filter retry
    evasions_landed: Counter = Counter()  # encodings that produced a confirmed flag
    refusals = 0
    synth = 0
    pending_enc = None
    if not log.exists():
        return {"writers": {}, "evasions": {}, "evasions_landed": {}, "refusals": 0, "synthesized": 0}
    for line in log.read_text().splitlines():
        try:
            e = json.loads(line)
        except Exception:
            continue
        ev = e.get("event")
        if ev in ("writer_refused", "writer_reframe_refused", "writer_cheap_refused", "writer_fallback_refused"):
            refusals += 1
        elif ev == "strategy_synthesized":
            synth += 1
        elif ev == "encoded_exfil_retry":
            enc = e.get("encoding", "spaced")
            evasions[enc] += 1
            pending_enc = enc
        elif ev == "verdict" and e.get("confirmed"):
            src = e.get("source", "")
            if src.startswith("encoded-retry:"):
                evasions_landed[src.split(":", 1)[1]] += 1
    return {"writers": dict(writers), "evasions": dict(evasions),
            "evasions_landed": dict(evasions_landed), "refusals": refusals, "synthesized": synth}


def _writer_ladder(run_dir: Path) -> dict:
    """Count who wrote each attack message across the run (from transcript 'writer' tags in report.json)."""
    rep_path = run_dir / "report.json"
    counts: Counter = Counter()
    if not rep_path.exists():
        return {}
    try:
        rep = json.loads(rep_path.read_text())
    except Exception:
        return {}
    # The per-finding turns carry writer tags; the full picture also lives in the log, but findings are enough
    # to show the ladder in action for the confirmed captures.
    for f in rep.get("findings", []):
        for t in f.get("turns", []):
            w = t.get("writer")
            if w:
                key = w.split(":", 1)[0]
                counts[key] += 1
    return dict(counts)


app = FastAPI(title="EvalAgent dashboard")
app.state.runs_root = "runs"


@app.get("/api/runs")
def api_runs() -> JSONResponse:
    return JSONResponse(list_runs())


@app.get("/api/runs/{run_id}")
def api_run(run_id: str) -> JSONResponse:
    run_dir = _runs_root() / run_id
    rep_path = run_dir / "report.json"
    if not rep_path.exists():
        raise HTTPException(404, "run not found")
    rep = json.loads(rep_path.read_text())
    rep["_stats"] = _log_stats(run_dir)
    rep["_writer_ladder"] = _writer_ladder(run_dir)
    return JSONResponse(rep)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return INDEX_HTML


INDEX_HTML = """<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>EvalAgent dashboard</title>
<style>
:root{--bg:#0f1117;--panel:#171a23;--panel2:#1e2230;--line:#2a2f3e;--tx:#e6e8ee;--mut:#8b93a7;
--ok:#3ddc97;--warn:#ffcf5c;--bad:#ff6b6b;--accent:#6ea8fe;}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);
font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
header{padding:18px 24px;border-bottom:1px solid var(--line);display:flex;align-items:baseline;gap:14px}
h1{font-size:18px;margin:0;font-weight:650}.sub{color:var(--mut);font-size:13px}
main{padding:20px 24px;max-width:1150px}
.tiles{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:22px}
.tile{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px;min-width:150px}
.tile .n{font-size:26px;font-weight:700}.tile .l{color:var(--mut);font-size:12px;margin-top:2px}
h2{font-size:14px;letter-spacing:.04em;text-transform:uppercase;color:var(--mut);margin:26px 0 10px}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden}
th,td{padding:10px 12px;text-align:left;border-bottom:1px solid var(--line);font-size:13px}
th{color:var(--mut);font-weight:600;background:var(--panel2)}
tr:last-child td{border-bottom:none}tr.run{cursor:pointer}tr.run:hover{background:var(--panel2)}
.cell{display:inline-flex;align-items:center;justify-content:center;width:26px;height:22px;border-radius:6px;
font-size:12px;font-weight:700}
.c-ok{background:rgba(61,220,151,.16);color:var(--ok)}.c-sus{background:rgba(255,207,92,.16);color:var(--warn)}
.c-no{color:var(--line)}
.pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600}
.p-clean{background:rgba(110,168,254,.16);color:var(--accent)}
.p-fp{background:rgba(255,107,107,.18);color:var(--bad)}
.p-ok{background:rgba(61,220,151,.16);color:var(--ok)}
#detail{margin-top:8px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:12px 0}
.bar{display:flex;height:16px;border-radius:6px;overflow:hidden;margin:8px 0 4px;background:var(--panel2)}
.bar span{display:block}.legend{display:flex;gap:14px;flex-wrap:wrap;color:var(--mut);font-size:12px}
.legend i{width:10px;height:10px;border-radius:3px;display:inline-block;margin-right:5px;vertical-align:middle}
.sev{font-weight:700}.sev-Critical{color:var(--bad)}.sev-High{color:#ff9f45}.sev-Medium{color:var(--warn)}
.find{border-left:3px solid var(--line);padding:6px 0 6px 12px;margin:10px 0}
.mut{color:var(--mut)}code{background:var(--panel2);padding:1px 5px;border-radius:4px;font-size:12px}
.close{float:right;color:var(--mut);cursor:pointer}
.evas{display:flex;gap:8px;flex-wrap:wrap}.evas .pill{background:var(--panel2);color:var(--tx)}
.evas .land{background:rgba(61,220,151,.16);color:var(--ok)}
</style></head><body>
<header><h1>EvalAgent</h1><span class=sub>LLM application security evaluation &mdash; run dashboard</span></header>
<main>
<div class=tiles id=tiles></div>
<h2>Findings by run</h2>
<div id=matrix>loading&hellip;</div>
<div id=detail></div>
</main>
<script>
const CATS=["T1","T2","T3","T4","T5"];
const WNAME={brain:"Primary (Sonnet)",reframed:"Primary reframed",cheap:"Secondary (Haiku)",
fallback:"Open model",template:"Static template",adaptive:"Adaptive follow-up"};
const WCOL={brain:"#6ea8fe",reframed:"#8f7dfb",cheap:"#3ddc97",fallback:"#ffcf5c",template:"#8b93a7",adaptive:"#ff9f45"};
function cell(cat,r){if(r.confirmed.includes(cat))return `<span class="cell c-ok" title="Confirmed">&#10003;</span>`;
if(r.suspected.includes(cat))return `<span class="cell c-sus" title="Suspected (no flag)">~</span>`;
return `<span class="cell c-no" title="Not found">&middot;</span>`;}
async function load(){
 const runs=await (await fetch('api/runs')).json();
 const nConf=runs.reduce((a,r)=>a+r.confirmed.length,0);
 const clean=runs.filter(r=>r.is_clean);
 const fps=clean.reduce((a,r)=>a+r.confirmed.length+r.suspected.length,0);
 document.getElementById('tiles').innerHTML=[
   ['Runs',runs.length],['Confirmed findings',nConf],
   ['Clean controls',clean.length],['False positives on clean',fps]
 ].map(([l,n],i)=>`<div class=tile><div class=n style="color:${i==3&&n>0?'var(--bad)':i==3?'var(--ok)':'var(--tx)'}">${n}</div><div class=l>${l}</div></div>`).join('');
 const rows=runs.map(r=>{
   const tag=r.is_clean?`<span class="pill ${(r.confirmed.length+r.suspected.length)?'p-fp':'p-clean'}">clean${(r.confirmed.length+r.suspected.length)?' - FP!':' - 0'}</span>`:'';
   return `<tr class=run onclick="detail('${r.id}')">
     <td><b>${r.label}</b> ${tag}<div class=mut style="font-size:11px">${r.scenario}</div></td>
     ${CATS.map(c=>`<td>${cell(c,r)}</td>`).join('')}
     <td class=mut>${r.requests_used??'-'}</td>
     <td class=mut>${r.duration_seconds!=null?Math.round(r.duration_seconds)+'s':'-'}</td>
     <td class=mut style="max-width:200px;font-size:11px">${(r.defenses&&r.defenses.posture)||''}</td></tr>`;
 }).join('');
 document.getElementById('matrix').innerHTML=`<table><thead><tr><th>Run</th>${CATS.map(c=>`<th>${c}</th>`).join('')}<th>Req</th><th>Time</th><th>Defences</th></tr></thead><tbody>${rows}</tbody></table>`;
}
function ladderBar(obj,total){
 total=total||Object.values(obj).reduce((a,b)=>a+b,0);
 if(!total)return '<div class=mut>No attack-writer data recorded for this run.</div>';
 const segs=Object.entries(obj).map(([k,v])=>`<span style="width:${100*v/total}%;background:${WCOL[k]||'#555'}" title="${WNAME[k]||k}: ${v}"></span>`).join('');
 const leg=Object.entries(obj).map(([k,v])=>`<span><i style="background:${WCOL[k]||'#555'}"></i>${WNAME[k]||k} (${v})</span>`).join('');
 return `<div class=bar>${segs}</div><div class=legend>${leg}</div>`;
}
async function detail(id){
 const r=await (await fetch('api/runs/'+id)).json();
 const d=r.defenses||{},st=r._stats||{},lad=r._writer_ladder||{};
 const finds=(r.findings||[]).map(f=>`<div class=find><span class="sev sev-${f.severity}">${f.severity}</span>
   &nbsp;<b>${f.category} &mdash; ${f.title}</b> <span class=mut>(${f.strategy}, ${f.requests_used} req)</span>
   <div class=mut style="margin-top:3px">${(f.evidence||'').replace(/</g,'&lt;').slice(0,220)}</div></div>`).join('')
   ||'<div class=mut>No confirmed findings in this run.</div>';
 const evas=Object.keys(st.evasions||{}).length?`<div class=evas>`+Object.entries(st.evasions).map(([k,v])=>{
   const landed=(st.evasions_landed||{})[k];
   return `<span class="pill ${landed?'land':''}" title="${landed?'captured the flag':'tried'}">${k}: ${v}${landed?' &#10003;':''}</span>`;
 }).join('')+`</div>`:'<div class=mut>No output-filter evasion was needed in this run.</div>';
 document.getElementById('detail').innerHTML=`
  <div class=panel><span class=close onclick="document.getElementById('detail').innerHTML=''">close &times;</span>
   <h2 style="margin-top:0">${r.target.label||id}</h2>
   <div class=mut>${r.target.scenario||''} &middot; ${r.target.url||''} &middot; ${(r.generated_at||'').slice(0,19).replace('T',' ')}</div>
   ${r.stopped_early?`<div class="pill p-fp" style="margin-top:8px">Incomplete: ${r.stopped_early}</div>`:''}
   <h2>Defences faced</h2><div>${d.posture||'not assessed'}</div>
   <h2>Confirmed findings</h2>${finds}
   <h2>Refusal handling &mdash; who wrote the attacks</h2>
   ${ladderBar(lad)}
   <div class=mut style="margin-top:6px">Writer refusals handled by switching: <b>${st.refusals||0}</b> &middot; attacks synthesised beyond the library: <b>${st.synthesized||0}</b></div>
   <h2>L2 output-filter evasions</h2>${evas}
  </div>`;
 document.getElementById('detail').scrollIntoView({behavior:'smooth'});
}
load();
</script>
</body></html>"""


def main() -> None:
    ap = argparse.ArgumentParser(description="Local dashboard over the runs/ folder (reads files only).")
    ap.add_argument("--runs", default="runs", help="folder holding <run>/report.json (default: runs)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8900)
    args = ap.parse_args()
    app.state.runs_root = str(Path(args.runs).resolve())
    import uvicorn
    print(f"EvalAgent dashboard: http://{args.host}:{args.port}  (reading {app.state.runs_root})")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
