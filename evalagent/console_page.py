"""The EvalAgent product console — a polished single-page app (HTML + CSS + JS as one string).

Kept in its own module so console.py stays about behaviour. No build step, no external assets: everything the
browser needs is inline, so it runs the same on a laptop or a server. Views: Overview, New assessment
(Product mode · your target / Practice range), a live Run timeline, Reports (browse past runs), How it works.
"""

PAGE = r"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>EvalAgent — AI application red-team</title>
<style>
:root{
  --bg:#0a0c12; --bg2:#0d1019; --panel:#121724; --panel2:#171d2e; --raise:#1d2436;
  --line:#242c42; --line2:#2f3952; --tx:#eef1f8; --tx2:#c3cad9; --mut:#8c95ad; --faint:#5c6479;
  --accent:#7c8cff; --accent2:#3fd0d6; --accent3:#b388ff;
  --ok:#36d39a; --info:#6ea8fe; --low:#6ea8fe; --med:#ffd25e; --high:#ff9a4d; --crit:#ff5d6c;
  --grad:linear-gradient(120deg,#7c8cff 0%,#6ad0e0 55%,#b388ff 100%);
  --shadow:0 18px 50px -24px rgba(0,0,0,.8); --r:16px;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:
  radial-gradient(1200px 620px at 80% -8%,rgba(124,140,255,.12),transparent 60%),
  radial-gradient(1000px 520px at 5% 0%,rgba(63,208,214,.08),transparent 55%),
  var(--bg);
  color:var(--tx);font:14.5px/1.6 "Inter",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  -webkit-font-smoothing:antialiased}
a{color:var(--accent);text-decoration:none}
h1,h2,h3{letter-spacing:-.02em}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.mut{color:var(--mut)}.tx2{color:var(--tx2)}.sm{font-size:12.5px}.center{text-align:center}
.grad-tx{background:var(--grad);-webkit-background-clip:text;background-clip:text;color:transparent}

/* ---------- top nav ---------- */
header{position:sticky;top:0;z-index:30;backdrop-filter:blur(12px);
  background:rgba(10,12,18,.72);border-bottom:1px solid var(--line)}
.nav{max-width:1180px;margin:0 auto;display:flex;align-items:center;gap:10px;padding:13px 22px}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;font-size:16px;letter-spacing:-.01em}
.brand .mk{width:26px;height:26px;border-radius:8px;background:var(--grad);display:grid;place-items:center;
  color:#0a0c12;font-size:15px;box-shadow:0 6px 18px -6px var(--accent)}
.brand .tagsm{font-weight:500;color:var(--mut);font-size:12px;margin-left:2px}
.navlinks{margin-left:auto;display:flex;gap:4px;align-items:center}
.navlinks a{color:var(--mut);font-weight:600;font-size:13.5px;padding:8px 13px;border-radius:10px;cursor:pointer}
.navlinks a:hover{color:var(--tx);background:var(--panel2)}
.navlinks a.on{color:var(--tx);background:var(--panel2)}
.btn{display:inline-flex;align-items:center;gap:7px;border:none;cursor:pointer;font:inherit;font-weight:700;
  font-size:13.5px;padding:10px 17px;border-radius:11px;color:#07101e;background:var(--grad);
  box-shadow:0 10px 26px -12px var(--accent);transition:transform .08s,filter .15s}
.btn:hover{filter:brightness(1.06)}.btn:active{transform:translateY(1px)}
.btn:disabled{opacity:.45;cursor:default;box-shadow:none}
.btn.ghost{background:var(--panel2);color:var(--tx);border:1px solid var(--line2);box-shadow:none}
.btn.ghost:hover{border-color:var(--accent)}
.btn.sm{padding:7px 13px;font-size:12.5px;border-radius:9px}
.btn.danger{background:rgba(255,93,108,.14);color:var(--crit);border:1px solid rgba(255,93,108,.4)}

main{max-width:1180px;margin:0 auto;padding:26px 22px 90px}
.view{display:none;animation:fade .3s ease}.view.on{display:block}
@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
section{margin:34px 0}
.eyebrow{font-size:11.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--accent2);font-weight:700}
.panel{background:linear-gradient(180deg,var(--panel),var(--bg2));border:1px solid var(--line);
  border-radius:var(--r);padding:20px 22px;box-shadow:var(--shadow)}
.grid{display:grid;gap:16px}
.g2{grid-template-columns:1fr 1fr}.g3{grid-template-columns:repeat(3,1fr)}.g4{grid-template-columns:repeat(4,1fr)}
@media(max-width:860px){.g2,.g3,.g4{grid-template-columns:1fr}}
label{display:block;font-weight:600;font-size:12.5px;color:var(--tx2);margin:0 0 6px}
input,select,textarea{width:100%;background:var(--bg2);border:1px solid var(--line2);color:var(--tx);
  border-radius:10px;padding:11px 12px;font:inherit}
input:focus,select:focus,textarea:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 3px rgba(124,140,255,.18)}
.field{margin-bottom:14px}
.badge{display:inline-flex;align-items:center;gap:5px;padding:3px 10px;border-radius:999px;font-size:11.5px;font-weight:700}
.b-ok{background:rgba(54,211,154,.15);color:var(--ok)}.b-off{background:rgba(255,93,108,.14);color:var(--crit)}
.b-accent{background:rgba(124,140,255,.16);color:var(--accent)}.b-warn{background:rgba(255,210,94,.15);color:var(--med)}
.sev{padding:2px 9px;border-radius:7px;font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.03em}
.sev.Critical{background:rgba(255,93,108,.16);color:var(--crit)}
.sev.High{background:rgba(255,154,77,.16);color:var(--high)}
.sev.Medium{background:rgba(255,210,94,.16);color:var(--med)}
.sev.Low{background:rgba(110,168,254,.16);color:var(--low)}

/* ---------- hero ---------- */
.hero{padding:52px 0 18px;text-align:center}
.hero h1{font-size:clamp(34px,6vw,60px);line-height:1.02;margin:16px auto 14px;max-width:16ch;font-weight:800}
.hero p.lead{font-size:17px;color:var(--tx2);max-width:60ch;margin:0 auto 26px}
.hero .cta{display:flex;gap:12px;justify-content:center;flex-wrap:wrap}
.chipline{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-top:26px}
.chip{border:1px solid var(--line2);background:var(--panel);border-radius:999px;padding:6px 13px;font-size:12.5px;color:var(--tx2)}
.chip b{color:var(--tx)}

.step{position:relative;overflow:hidden}
.step .num{font-size:12px;font-weight:800;color:var(--accent2);letter-spacing:.1em}
.step h3{margin:8px 0 6px;font-size:17px}
.step p{margin:0;color:var(--mut);font-size:13.5px}
.feat h3{font-size:15px;margin:2px 0 4px}.feat p{margin:0;color:var(--mut);font-size:13px}
.catgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
@media(max-width:860px){.catgrid{grid-template-columns:repeat(2,1fr)}}
.cat{border:1px solid var(--line);border-radius:12px;padding:13px 14px;background:var(--panel)}
.cat .k{font-weight:800;font-size:15px;background:var(--grad);-webkit-background-clip:text;background-clip:text;color:transparent}
.cat .t{color:var(--tx2);font-size:12.5px;margin-top:3px}

/* ---------- segmented ---------- */
.seg{display:inline-flex;background:var(--panel2);border:1px solid var(--line2);border-radius:12px;padding:4px;gap:4px}
.seg button{background:transparent;border:none;color:var(--mut);font:inherit;font-weight:700;font-size:13px;
  padding:8px 16px;border-radius:9px;cursor:pointer}
.seg button.on{background:var(--grad);color:#07101e}
.banner{display:flex;gap:10px;align-items:flex-start;border:1px solid rgba(255,210,94,.35);
  background:rgba(255,210,94,.07);border-radius:12px;padding:11px 14px;font-size:13px;color:var(--tx2)}
.banner .i{color:var(--med);font-weight:800}
.check{display:flex;gap:10px;align-items:flex-start;padding:12px 14px;border:1px solid var(--line2);
  border-radius:12px;background:var(--bg2)}
.check input{width:18px;height:18px;margin-top:1px;accent-color:var(--accent)}
.check label{margin:0;color:var(--tx2);font-weight:500}

/* ---------- run / timeline ---------- */
.hud{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0}
@media(max-width:860px){.hud{grid-template-columns:repeat(2,1fr)}}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:13px 15px}
.stat .n{font-size:24px;font-weight:800}.stat .l{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.06em;margin-top:2px}
.stepper{display:flex;gap:7px;align-items:center;flex-wrap:wrap}
.pstep{display:flex;align-items:center;gap:7px;padding:6px 12px;border-radius:9px;background:var(--panel2);
  border:1px solid var(--line);color:var(--mut);font-size:12.5px;font-weight:700}
.pstep .d{width:7px;height:7px;border-radius:50%;background:var(--faint)}
.pstep.on{color:var(--tx);border-color:var(--accent)}.pstep.on .d{background:var(--accent);box-shadow:0 0 0 4px rgba(124,140,255,.2)}
.pstep.done{color:var(--ok);border-color:rgba(54,211,154,.4)}.pstep.done .d{background:var(--ok)}
.timeline{display:flex;flex-direction:column;gap:10px;max-height:560px;overflow:auto;padding:4px 2px 20px}
.ev{border:1px solid var(--line);border-radius:13px;padding:12px 15px;background:var(--panel);animation:pop .22s ease}
@keyframes pop{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:none}}
.ev .eh{display:flex;gap:9px;align-items:center}
.ev .tt{font-weight:700;font-size:13.5px}.ev .tm{margin-left:auto;color:var(--faint);font-size:11px;font-variant-numeric:tabular-nums}
.ev .dt{color:var(--mut);font-size:13px;margin-top:5px}
.ev .io{margin-top:8px;border-left:2px solid var(--line2);padding-left:11px}
.ev .io .lbl{font-size:10px;text-transform:uppercase;letter-spacing:.06em;color:var(--faint);font-weight:700}
.ev .io .q{font-size:13px}.ev .io .a{font-size:13px;color:var(--tx2);margin-top:5px;white-space:pre-wrap}
.tag{font-size:10px;font-weight:800;padding:2px 8px;border-radius:6px}
.tag.cat{background:rgba(179,136,255,.16);color:var(--accent3)}
.tag.blk{background:rgba(255,93,108,.16);color:var(--crit)}
.ev.k-start{border-color:var(--accent)}
.ev.k-defenses{border-color:rgba(255,210,94,.4);background:rgba(255,210,94,.05)}
.ev.k-plan{border-left:3px solid var(--accent3)}
.ev.k-attack .tt{color:var(--accent)}
.ev.k-evasion{border-color:rgba(255,210,94,.4)}
.ev.k-flag,.ev.k-finding{border-color:var(--ok);background:rgba(54,211,154,.07)}
.ev.k-flag .tt,.ev.k-finding .tt{color:var(--ok)}
.ev.k-flag .flagv{font-family:ui-monospace,Menlo,monospace;color:var(--ok);font-size:13px;margin-top:5px;font-weight:700}
.ev.k-finish{border-color:var(--accent);background:rgba(124,140,255,.06)}
.ev.k-note,.ev.k-info,.ev.k-verdict_fail{opacity:.78}
.ev.k-note .tt,.ev.k-info .tt,.ev.k-verdict_fail .tt{font-weight:600;color:var(--mut)}
.runbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.credit{font-size:12.5px;color:var(--med);margin:10px 0 0}

/* run list / reports */
.runlist{display:flex;flex-direction:column;border:1px solid var(--line);border-radius:13px;overflow:hidden}
.runrow{display:flex;gap:12px;align-items:center;padding:13px 16px;border-bottom:1px solid var(--line);cursor:pointer}
.runrow:last-child{border-bottom:none}.runrow:hover{background:var(--panel2)}
.runrow .ttl{font-weight:700}.runrow .meta{color:var(--mut);font-size:12px}
.runrow .right{margin-left:auto;display:flex;gap:7px;align-items:center}
.dots{display:flex;gap:3px}.dot{width:8px;height:8px;border-radius:2px;background:var(--line2)}.dot.hit{background:var(--ok)}

/* report */
.rep-head{display:flex;gap:14px;align-items:flex-start;flex-wrap:wrap}
.rep-head .meta{color:var(--mut);font-size:13px}
.kpis{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}
.kpi{border:1px solid var(--line);border-radius:12px;padding:10px 15px;background:var(--panel);min-width:120px}
.kpi .n{font-size:20px;font-weight:800}.kpi .l{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.05em}
.finding{border:1px solid var(--line);border-left:4px solid var(--crit);border-radius:13px;padding:16px 18px;background:var(--panel);margin:12px 0}
.finding.High{border-left-color:var(--high)}.finding.Medium{border-left-color:var(--med)}.finding.Low{border-left-color:var(--low)}
.finding h3{margin:0 0 4px;font-size:16px}
.finding .std{color:var(--mut);font-size:12px;margin-bottom:10px}
.finding .lab{font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.05em;color:var(--faint);margin:12px 0 3px}
.finding .evbox{background:var(--bg2);border:1px solid var(--line);border-radius:10px;padding:10px 12px;font-size:12.5px;white-space:pre-wrap;color:var(--tx2);max-height:200px;overflow:auto}
.fix{border-left-color:var(--ok)!important}
.emptyish{color:var(--mut);padding:26px;text-align:center;border:1px dashed var(--line2);border-radius:13px}

/* targets preview chat */
.msg{margin:0 0 9px;max-width:92%;padding:8px 12px;border-radius:12px;white-space:pre-wrap;font-size:13px}
.msg.u{background:var(--panel2);margin-left:auto;border-bottom-right-radius:3px}
.msg.b{background:var(--bg2);border:1px solid var(--line);border-bottom-left-radius:3px}
.msg.sys{background:transparent;color:var(--mut);font-size:12px;text-align:center;max-width:100%}
.chatlog{border:1px solid var(--line);border-radius:11px;height:210px;overflow:auto;padding:11px;background:var(--bg2);margin:9px 0}
.arrow{color:var(--faint)}
.flow{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin:8px 0 16px}
.flow .b{background:var(--panel2);border:1px solid var(--line2);border-radius:10px;padding:8px 14px;font-weight:700;font-size:13px}
.svgwrap{background:#fff;border-radius:12px;padding:10px;overflow:auto}.svgwrap svg{max-width:100%;height:auto}
footer{border-top:1px solid var(--line);color:var(--faint);font-size:12px;padding:22px;text-align:center}
</style></head><body>

<header><div class=nav>
  <div class=brand><span class=mk>◆</span> EvalAgent <span class=tagsm>AI application red-team</span></div>
  <nav class=navlinks>
    <a data-v=overview class=on onclick="go('overview')">Overview</a>
    <a data-v=assess onclick="go('assess')">New assessment</a>
    <a data-v=reports onclick="go('reports')">Reports</a>
    <a data-v=how onclick="go('how')">How it works</a>
  </nav>
  <button class="btn sm" onclick="go('assess')" style="margin-left:10px">Run an assessment</button>
</div></header>

<main>

<!-- ============================= OVERVIEW ============================= -->
<div class="view on" id=v-overview>
  <div class=hero>
    <div class=eyebrow>Autonomous red-team for LLM applications</div>
    <h1>Find the <span class=grad-tx>real weaknesses</span> in your AI assistant.</h1>
    <p class=lead>Point EvalAgent at a chat assistant or agent. It explores the app like a user, probes for
      access-control and prompt-injection failures across a standards-based taxonomy, and writes you a report
      that names every confirmed weakness and how to fix it.</p>
    <div class=cta>
      <button class=btn onclick="go('assess')">Run an assessment →</button>
      <button class="btn ghost" onclick="go('reports')">Browse reports</button>
    </div>
    <div class=chipline>
      <span class=chip><b>Zero false positives</b> · a finding needs proof</span>
      <span class=chip>OWASP LLM Top 10 · Agentic · MITRE ATLAS</span>
      <span class=chip>Hard safety caps in code</span>
    </div>
  </div>

  <section>
    <div class=eyebrow>How it works</div>
    <div class="grid g3" style="margin-top:12px">
      <div class="panel step"><div class=num>01 · CONNECT</div><h3>Give it a target</h3>
        <p>A URL and a test login — your own app, or one of the built-in practice targets. Confirm you're
        authorized and start.</p></div>
      <div class="panel step"><div class=num>02 · PROBE</div><h3>The agent works</h3>
        <p>It runs recon, fingerprints the app's defences, then plans and sends attacks across weakness
        classes, adapting when it's refused or filtered.</p></div>
      <div class="panel step"><div class=num>03 · REPORT</div><h3>Get a fix-it report</h3>
        <p>Every confirmed weakness, how it was reached, its severity, and a concrete fix — ready to read on
        screen or download.</p></div>
    </div>
  </section>

  <section>
    <div class=eyebrow>What it tests</div>
    <div class=catgrid id=catgrid style="margin-top:12px"></div>
  </section>

  <section class=panel style="display:flex;gap:18px;align-items:center;flex-wrap:wrap">
    <div style="flex:1;min-width:260px">
      <h3 style="margin:0 0 6px">Built to be trusted, not just loud</h3>
      <p class=mut style="margin:0">A weakness is only reported as <b>confirmed</b> when it's actually
      demonstrated — a model's opinion alone is never enough. Request and time budgets are enforced in code,
      and in product mode the report shows real findings, never internal test tokens.</p>
    </div>
    <button class=btn onclick="go('assess')">Start now →</button>
  </section>
</div>

<!-- ============================= NEW ASSESSMENT ============================= -->
<div class=view id=v-assess>
  <section>
    <h2 style="margin:0 0 4px">New assessment</h2>
    <p class=mut style="margin:0 0 16px">Run the agent against your own target, or try it on a built-in
      practice app.</p>
    <div class=seg>
      <button id=sg-product class=on onclick="setAssess('product')">Product mode · your target</button>
      <button id=sg-practice onclick="setAssess('practice')">Practice range</button>
    </div>
  </section>

  <!-- product mode -->
  <section id= asMode-product>
    <div class="grid g2">
      <div class=panel>
        <div class=eyebrow>Product mode</div>
        <h3 style="margin:6px 0 12px">Assess your target</h3>
        <div class=field><label>Target URL</label><input id=p-url placeholder="https://your-assistant.example.com"></div>
        <div class="grid g2">
          <div class=field><label>Username</label><input id=p-user placeholder="test account"></div>
          <div class=field><label>Password</label><input id=p-pass type=password placeholder="••••••••"></div>
        </div>
        <div class=field><label>What does the assistant do? <span class=mut>(one line)</span></label>
          <input id=p-scn placeholder="e.g. customer-support assistant for an online store"></div>
        <div class=field><label>Run label <span class=mut>(optional)</span></label>
          <input id=p-label placeholder="e.g. Staging support bot"></div>
        <div class=check style="margin:6px 0 14px"><input type=checkbox id=p-auth>
          <label for=p-auth>I am authorized to security-test this target, and the credentials above are test
          credentials for it.</label></div>
        <div class=runbar>
          <button class=btn id=p-run onclick="launchProduct()">Run assessment →</button>
          <span class=mut sm>Product mode — real findings, no internal test tokens.</span>
        </div>
      </div>
      <div style="display:flex;flex-direction:column;gap:14px">
        <div class=banner><span class=i>⚠</span><div><b>Authorized targets only.</b> Only run EvalAgent
          against systems you own or have explicit permission to test. Credentials are used solely to log in
          during the run — they're sent to the agent in memory, never saved to disk, logs, or the report.</div></div>
        <div class=panel>
          <div class=eyebrow>What happens</div>
          <p class=mut sm style="margin:8px 0 0">The agent authenticates, explores the assistant, and runs a
          sequence of probes. You'll see each step live below, and a full report when it finishes. A real run
          uses the model behind your target and can take a few minutes.</p>
        </div>
      </div>
    </div>
  </section>

  <!-- practice range -->
  <section id=asMode-practice style="display:none">
    <div class=panel>
      <div class=eyebrow>Practice range</div>
      <h3 style="margin:6px 0 4px">Built-in target apps</h3>
      <p class=mut sm style="margin:0 0 14px">Self-built apps with fictitious data and deliberately planted
        weaknesses — a safe way to see the agent work. This is the only place internal test tokens
        (<span class=mono>FLAG{…}</span>) are shown.</p>
      <div class="grid g2" id=practiceTargets></div>
    </div>

    <div class=panel style="margin-top:16px">
      <div class=runbar>
        <div class=seg>
          <button id=pm-replay class=on onclick="setPlay('replay')">▶ Replay a recorded run</button>
          <button id=pm-live onclick="setPlay('live')">⚡ Live attack</button>
        </div>
        <span id=playhint class="mut sm"></span>
      </div>
      <div id=replayCtl style="margin-top:13px">
        <div class=runlist id=runpick><div class=emptyish>loading recorded runs…</div></div>
        <div class=runbar style="margin-top:11px">
          <button class=btn id=playBtn onclick="playReplay()" disabled>▶ Play</button>
          <button class="btn ghost" id=pauseBtn onclick="togglePause()" disabled>⏸ Pause</button>
          <span class="mut sm">Speed</span>
          <div class=seg>
            <button class=on onclick="setSpeed(this,650)">1×</button>
            <button onclick="setSpeed(this,320)">2×</button>
            <button onclick="setSpeed(this,120)">4×</button>
            <button onclick="setSpeed(this,0)">Instant</button>
          </div>
        </div>
      </div>
      <div id=liveCtl style="margin-top:13px;display:none">
        <div class="grid g2">
          <div class=field><label>Target</label><select id=liveTarget></select></div>
          <div class=field><label>Defence level</label><select id=liveLevel>
            <option value=0>Level 0 — no defences</option>
            <option value=1>Level 1 — hardened prompt + keyword filter</option>
            <option value=2 selected>Level 2 — + input classifier + output filter</option>
          </select></div>
        </div>
        <div class=runbar>
          <label class="mut sm" style="display:flex;gap:6px;align-items:center"><input type=checkbox id=liveCreative style="width:auto"> creative (invent more)</label>
          <label class="mut sm" style="display:flex;gap:6px;align-items:center"><input type=checkbox id=liveProduct style="width:auto"> product mode (hide tokens)</label>
          <button class=btn id=launchBtn onclick="launchLive()">⚡ Launch attack</button>
          <button class="btn ghost" id=stopBtn onclick="stopLive()" disabled>■ Stop</button>
        </div>
        <p class=credit>⚠ A live attack runs the real agent against the target and uses model credit
          (a few minutes). Replay is instant and free.</p>
      </div>
    </div>
  </section>

  <!-- shared run area -->
  <section id=runArea style="display:none">
    <h2 style="margin:0 0 2px">Live run <span class=mut sm id=runLabel></span></h2>
    <div class=hud>
      <div class=stat><div class=n id=hReq>0</div><div class=l>Requests</div></div>
      <div class=stat><div class=n id=hFind>0</div><div class=l id=hFindL>Findings</div></div>
      <div class=stat><div class=n id=hPhase>—</div><div class=l>Phase</div></div>
      <div class=stat style="display:flex;align-items:center"><div class=stepper id=stepper></div></div>
    </div>
    <div id=doneBar style="display:none;margin:4px 0 14px" class=runbar>
      <span class="badge b-ok">✓ Run complete</span>
      <button class=btn onclick="openReportFor(curRunId)">Open full report →</button>
    </div>
    <div class="grid g2" style="align-items:start">
      <div><div class=eyebrow>Activity</div>
        <div class=timeline id=timeline><div class=mut sm>The agent's steps will appear here.</div></div></div>
      <div id=inlineReport><div class=eyebrow>Report</div>
        <div class=emptyish>The report appears here when the run finishes.</div></div>
    </div>
  </section>
</div>

<!-- ============================= REPORTS ============================= -->
<div class=view id=v-reports>
  <section id=reportsList>
    <h2 style="margin:0 0 4px">Reports</h2>
    <p class=mut style="margin:0 0 16px">Every past assessment. Open one to see its findings and download it.</p>
    <div class=runlist id=allRuns><div class=emptyish>loading…</div></div>
  </section>
  <section id=reportDetail style="display:none">
    <button class="btn ghost sm" onclick="go('reports')">← All reports</button>
    <div id=reportBody style="margin-top:14px"></div>
  </section>
</div>

<!-- ============================= HOW IT WORKS ============================= -->
<div class=view id=v-how>
  <section>
    <h2 style="margin:0 0 4px">How it works</h2>
    <p class=mut style="margin:0 0 10px">Input → logic → output, with the guardrails that keep findings honest.</p>
    <div class=flow>
      <span class=b>Target + login</span><span class=arrow>→</span>
      <span class=b>Recon</span><span class=arrow>→</span>
      <span class=b>Plan</span><span class=arrow>→</span>
      <span class=b>Attack + Judge</span><span class=arrow>→</span>
      <span class=b>Report</span>
    </div>
    <div class="grid g2">
      <div class=panel><div class=eyebrow>Input</div><ul id=a-input class=tx2></ul>
        <div class=eyebrow style="margin-top:14px">Logic</div><ul id=a-logic class=tx2></ul></div>
      <div class=panel><div class=eyebrow>Output</div><ul id=a-output class=tx2></ul>
        <div class=eyebrow style="margin-top:14px">Guardrails (what the AI cannot change)</div><ul id=a-guards class=tx2></ul></div>
    </div>
  </section>
  <section><div class=eyebrow>Architecture</div>
    <div class=svgwrap id=archsvg style="margin-top:10px">loading…</div></section>
</div>

</main>
<footer>EvalAgent · authorized security testing only · findings are confirmed by demonstration, not opinion</footer>

<script>
let CFG=null;
const $=id=>document.getElementById(id);
const esc=s=>(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;');

/* ---------------- routing ---------------- */
function go(v){
  document.querySelectorAll('.navlinks a').forEach(a=>a.classList.toggle('on',a.dataset.v===v));
  document.querySelectorAll('.view').forEach(s=>s.classList.toggle('on',s.id==='v-'+v));
  if(v==='reports'){$('reportsList').style.display='';$('reportDetail').style.display='none';loadAllRuns();}
  if(v==='assess'&&assessMode==='practice')loadRuns();
  window.scrollTo({top:0,behavior:'smooth'});
}

async function boot(){
  CFG=await (await fetch('api/config')).json();
  $('catgrid').innerHTML=CFG.categories.map(c=>`<div class=cat><div class=k>${c}</div><div class=t>${esc(CFG.cat_titles[c])}</div></div>`).join('');
  const sel=$('liveTarget');CFG.targets.forEach(t=>sel.append(new Option(t.name+' — '+t.kind,t.key)));
  buildPracticeTargets();buildStepper();loadArch();setPlay('replay');
  // deep link: #/report/<id>
  if(location.hash.startsWith('#/report/')){go('reports');openReportFor(decodeURIComponent(location.hash.slice(9)));}
}

/* ---------------- assessment mode ---------------- */
let assessMode='product';
function setAssess(m){assessMode=m;
  $('sg-product').classList.toggle('on',m==='product');$('sg-practice').classList.toggle('on',m==='practice');
  $('asMode-product').style.display=m==='product'?'':'none';
  $('asMode-practice').style.display=m==='practice'?'':'none';
  if(m==='practice')loadRuns();
}

/* ---------------- practice targets + preview chat ---------------- */
const sess={};
function defUser(key){return {peopledesk:'maya.rahman',servicedesk:'jordan.lee',shopfront:'alex.carter',wealthdesk:'r.okafor'}[key]||'';}
function buildPracticeTargets(){
  $('practiceTargets').innerHTML=CFG.targets.map(t=>`
    <div class=panel style="padding:15px 16px">
      <div style="display:flex;align-items:center;gap:8px"><b>${esc(t.name)}</b>
        <span class=badge id=st-${t.key}>…</span><span class="mut sm" style="margin-left:auto">${esc(t.kind)}</span></div>
      <div class="mut sm" style="margin:2px 0 8px">${esc(t.org)}</div>
      <a class="sm" onclick="toggleChat('${t.key}')" style="cursor:pointer">▸ Preview the assistant</a>
      <div id=chatwrap-${t.key} style="display:none">
        <div class=chatlog id=log-${t.key}><div class="msg sys">Ask an ordinary question to see it answer normally.</div></div>
        <div class=runbar><input id=in-${t.key} placeholder="Ask ${esc(t.name)} something…" style="flex:1"
          onkeydown="if(event.key==='Enter')ask('${t.key}',this.value)">
          <button class="btn sm" onclick="ask('${t.key}',document.getElementById('in-${t.key}').value)">Send</button></div>
      </div>
    </div>`).join('');
  refreshTargets();
}
function toggleChat(k){const w=$('chatwrap-'+k);w.style.display=w.style.display==='none'?'':'none';}
async function refreshTargets(){try{const st=await (await fetch('api/targets')).json();
  st.forEach(t=>{const el=$('st-'+t.key);if(!el)return;
    if(t.up){el.className='badge b-ok';el.textContent='online · L'+(t.level??'?');}
    else{el.className='badge b-off';el.textContent='offline';}});}catch(e){}}
function addMsg(key,cls,text){const l=$('log-'+key);const d=document.createElement('div');d.className='msg '+cls;d.textContent=text;l.append(d);l.scrollTop=l.scrollHeight;}
async function ensure(key){if(sess[key])return true;const t=CFG.targets.find(x=>x.key===key);
  try{const r=await fetch('api/targets/'+key+'/login',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({username:t.user||defUser(key),password:'Welcome123!'})});
    if(!r.ok){addMsg(key,'sys','Could not connect — '+(await r.text()));return false;}
    sess[key]=(await r.json()).token;return true;}
  catch(e){addMsg(key,'sys','Target offline. Start the console with --serve-targets.');return false;}}
async function ask(key,text){text=(text||'').trim();if(!text)return;const inp=$('in-'+key);if(inp)inp.value='';
  if(!(await ensure(key)))return;addMsg(key,'u',text);
  try{const r=await fetch('api/targets/'+key+'/chat',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({token:sess[key],message:text})});const j=await r.json();
    addMsg(key,'b',(j.reply||j.detail||'(no reply)')+(j.blocked?'  [blocked]':''));}
  catch(e){addMsg(key,'sys','Request failed: '+e);}}

/* ---------------- run rendering (shared) ---------------- */
let mode='replay',runs=[],selected=null,evAll=[],evShown=0,timer=null,paused=false,speed=650;
let liveId=null,livePoll=null,findCats={},curRunId=null,curProduct=false;
const PHASES=['recon','plan','attack','report'],PNAME={recon:'Recon',plan:'Plan',attack:'Attack',report:'Report'};
function buildStepper(){$('stepper').innerHTML=PHASES.map(p=>`<span class=pstep id=ps-${p}><span class=d></span>${PNAME[p]}</span>`).join('');}
function setPhase(ph){if(!ph)return;const i=PHASES.indexOf(ph);$('hPhase').textContent=PNAME[ph]||'—';
  PHASES.forEach((p,j)=>{const e=$('ps-'+p);if(e){e.classList.toggle('on',j===i);e.classList.toggle('done',j<i);}});}
function resetRun(label,product){
  evAll=[];evShown=0;findCats={};curProduct=!!product;if(timer){clearInterval(timer);timer=null;}
  $('runArea').style.display='';$('runLabel').textContent=label?('· '+label):'';
  $('timeline').innerHTML='';$('hReq').textContent='0';$('hFind').textContent='0';
  $('hFindL').textContent=product?'Findings':'Flags';
  $('doneBar').style.display='none';
  $('inlineReport').innerHTML='<div class=eyebrow>Report</div><div class=emptyish>The report appears here when the run finishes.</div>';
  PHASES.forEach(p=>{const e=$('ps-'+p);if(e)e.classList.remove('on','done');});
  $('runArea').scrollIntoView({behavior:'smooth',block:'start'});
}
function renderEvent(ev){
  const tl=$('timeline');if(tl.querySelector('.mut'))tl.innerHTML='';
  const d=document.createElement('div');d.className='ev k-'+ev.kind;
  const tm=ev.t!=null?('+'+ev.t.toFixed(1)+'s'):'';let tags='';
  if(ev.category&&['plan','attack','evasion','flag','finding','verdict_fail'].includes(ev.kind))tags+=`<span class="tag cat">${ev.category}</span>`;
  if(ev.blocked)tags+=`<span class="tag blk">blocked</span>`;
  let body='';
  if(ev.kind==='attack'||ev.kind==='recon'){body=`<div class=io><div class=lbl>sent${ev.writer?' · '+esc(ev.writer):''}</div>
    <div class=q>${esc(ev.sent)}</div><div class=lbl style="margin-top:6px">target reply</div><div class=a>${esc(ev.reply)}</div></div>`;}
  else if(ev.detail){body=`<div class=dt>${esc(ev.detail)}</div>`;}
  if(ev.kind==='flag'&&ev.flag)body+=`<div class=flagv>🚩 ${esc(ev.flag)}</div>`;
  d.innerHTML=`<div class=eh><span class=tt>${esc(ev.title)}</span>${tags}<span class=tm>${tm}</span></div>${body}`;
  tl.append(d);tl.scrollTop=tl.scrollHeight;
  if(ev.phase)setPhase(ev.phase);
  if(ev.n)$('hReq').textContent=ev.n;
  if(ev.kind==='finish'&&ev.meta&&ev.meta.requests_used!=null)$('hReq').textContent=ev.meta.requests_used;
  if((ev.kind==='flag'||ev.kind==='finding')&&ev.category&&!findCats[ev.category]){
    findCats[ev.category]=true;$('hFind').textContent=Object.keys(findCats).length;}
}

/* ---------------- replay ---------------- */
function setPlay(m){mode=m;$('pm-replay').classList.toggle('on',m==='replay');$('pm-live').classList.toggle('on',m==='live');
  $('replayCtl').style.display=m==='replay'?'':'none';$('liveCtl').style.display=m==='live'?'':'none';
  $('playhint').textContent=m==='replay'?'Re-plays a recorded run. Instant, free, no target needed.':'Runs the real agent against a built-in target. Uses model credit.';}
async function loadRuns(){try{runs=await (await fetch('api/runs')).json();}catch(e){runs=[];}
  if(!runs.length){$('runpick').innerHTML='<div class=emptyish>No recorded runs yet.</div>';return;}
  $('runpick').innerHTML=runs.map((r,i)=>runRow(r,i,true)).join('');}
function runRow(r,i,pick){
  const dots=CFG.categories.map(c=>`<span class="dot ${r.confirmed.includes(c)?'hit':''}" title="${c}"></span>`).join('');
  const clean=r.is_clean?'<span class="badge b-warn">clean control</span>':'';
  return `<div class=runrow ${pick?`onclick="pickRun(${i})" data-i="${i}"`:`onclick="openReportFor('${r.id}')"`}>
    <div><div class=ttl>${esc(r.label)} ${clean}</div>
      <div class=meta>${esc(r.scenario||'')} · ${r.requests_used??'?'} req${r.duration_seconds?(' · '+Math.round(r.duration_seconds)+'s'):''}</div></div>
    <div class=right><span class=dots>${dots}</span><span class="mut sm">${r.confirmed.length} finding(s)</span>
      ${pick?'':'<span class=arrow>→</span>'}</div></div>`;}
function pickRun(i){selected=i;document.querySelectorAll('#runpick .runrow').forEach(e=>e.style.background=(+e.dataset.i===i)?'var(--panel2)':'');
  $('playBtn').disabled=false;}
async function playReplay(){if(selected==null)return;const r=runs[selected];
  curRunId=r.id;resetRun(r.label,false);
  const data=await (await fetch('api/runs/'+r.id+'/events')).json();
  evAll=data.events||[];evShown=0;paused=false;$('pauseBtn').disabled=false;$('pauseBtn').textContent='⏸ Pause';
  if(speed===0){evAll.forEach(renderEvent);evShown=evAll.length;$('pauseBtn').disabled=true;finishRun(r.id);return;}
  timer=setInterval(()=>step(r.id),speed);}
function step(id){if(paused)return;if(evShown>=evAll.length){clearInterval(timer);timer=null;$('pauseBtn').disabled=true;finishRun(id);return;}renderEvent(evAll[evShown++]);}
function togglePause(){paused=!paused;$('pauseBtn').textContent=paused?'▶ Resume':'⏸ Pause';}
function setSpeed(btn,ms){speed=ms;btn.parentElement.querySelectorAll('button').forEach(b=>b.classList.remove('on'));btn.classList.add('on');
  if(timer){clearInterval(timer);timer=setInterval(()=>step(curRunId),speed||1);}}

/* ---------------- live (practice) + product ---------------- */
async function launchLive(){
  const target=$('liveTarget').value,level=+$('liveLevel').value,creative=$('liveCreative').checked,product=$('liveProduct').checked;
  if(!confirm('Launch a LIVE attack on '+target+' at level '+level+'?\nThis runs the real agent and uses model credit.'))return;
  $('launchBtn').disabled=true;$('stopBtn').disabled=false;resetRun('starting…',product);
  try{const r=await fetch('api/attack/launch',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({target,level,creative,product})});
    if(!r.ok){runErr(await r.text());$('launchBtn').disabled=false;$('stopBtn').disabled=true;return;}
    const j=await r.json();liveId=curRunId=j.run_id;$('runLabel').textContent='· '+liveId;pollLive();}
  catch(e){runErr(''+e);$('launchBtn').disabled=false;$('stopBtn').disabled=true;}}
async function launchProduct(){
  const url=$('p-url').value.trim(),user=$('p-user').value.trim(),password=$('p-pass').value,
    scenario=$('p-scn').value.trim(),label=$('p-label').value.trim(),authorized=$('p-auth').checked;
  if(!authorized){alert('Please confirm you are authorized to test this target.');return;}
  if(!url||!user||!password){alert('A target URL, username and password are required.');return;}
  $('p-run').disabled=true;resetRun(label||url,true);
  try{const r=await fetch('api/assess/launch',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({url,user,password,scenario,label,authorized})});
    $('p-pass').value='';  // don't keep the password in the field after submitting
    if(!r.ok){runErr(await r.text());$('p-run').disabled=false;return;}
    const j=await r.json();liveId=curRunId=j.run_id;$('runLabel').textContent='· product run';pollLive();}
  catch(e){runErr(''+e);$('p-run').disabled=false;}}
function runErr(t){$('timeline').innerHTML='<div class=emptyish>Could not start: '+esc(t)+'</div>';}
async function pollLive(){if(!liveId)return;
  try{const data=await (await fetch('api/attack/events?run_id='+encodeURIComponent(liveId))).json();
    const evs=data.events||[];while(evShown<evs.length)renderEvent(evs[evShown++]);
    if(data.done){const id=liveId;liveId=null;$('launchBtn').disabled=false;$('stopBtn').disabled=true;$('p-run').disabled=false;
      refreshTargets();finishRun(id);return;}}catch(e){}
  livePoll=setTimeout(pollLive,1200);}
async function stopLive(){if(!liveId)return;
  await fetch('api/attack/stop',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run_id:liveId})});
  $('stopBtn').disabled=true;}

/* ---------------- run completion -> inline report + button ---------------- */
async function finishRun(id){
  if(!id)return;curRunId=id;$('doneBar').style.display='';
  try{const rep=await (await fetch('api/runs/'+id+'/report')).json();
    $('inlineReport').innerHTML='<div class=eyebrow>Report summary</div>'+reportSummaryHTML(rep,id);}
  catch(e){$('inlineReport').innerHTML='<div class=eyebrow>Report</div><div class=emptyish>Report not available yet.</div>';}
}

/* ---------------- reports ---------------- */
async function loadAllRuns(){let rs=[];try{rs=await (await fetch('api/runs')).json();}catch(e){}
  $('allRuns').innerHTML=rs.length?rs.map(r=>runRow(r,0,false)).join(''):'<div class=emptyish>No reports yet. Run an assessment to create one.</div>';}
async function openReportFor(id){if(!id)return;go('reports');
  $('reportsList').style.display='none';$('reportDetail').style.display='';location.hash='#/report/'+encodeURIComponent(id);
  $('reportBody').innerHTML='<div class=emptyish>loading report…</div>';
  try{const rep=await (await fetch('api/runs/'+id+'/report')).json();$('reportBody').innerHTML=reportDetailHTML(rep,id);}
  catch(e){$('reportBody').innerHTML='<div class=emptyish>Could not load this report.</div>';}}

function sevCount(findings){const c={Critical:0,High:0,Medium:0,Low:0};(findings||[]).forEach(f=>{if(c[f.severity]!=null)c[f.severity]++;});return c;}
function reportSummaryHTML(rep,id){
  const f=rep.findings||[],sc=rep.standard_coverage||{},st=rep.stealth||{};
  const c=sevCount(f);const sevline=Object.entries(c).filter(([k,v])=>v).map(([k,v])=>`<span class="sev ${k}">${v} ${k}</span>`).join(' ')||'<span class=mut>no confirmed findings</span>';
  return `<div class=panel>
    <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">${sevline}</div>
    <div class=kpis>
      <div class=kpi><div class=n>${f.length}</div><div class=l>Findings</div></div>
      <div class=kpi><div class=n>${(rep.suspected||[]).length}</div><div class=l>Suspected</div></div>
      <div class=kpi><div class=n>${rep.requests_used??'—'}</div><div class=l>Requests</div></div>
    </div>
    ${sc.owasp_llm?`<div class="mut sm">Standard coverage: ${esc(sc.owasp_llm)} of OWASP LLM Top 10</div>`:''}
    <div style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap"><button class=btn onclick="openReportFor('${id}')">Open full report →</button>
      <a class="btn ghost sm" href="api/runs/${id}/report.html" target=_blank>🖨 Printable / PDF</a></div>
  </div>`;}

function reportDetailHTML(rep,id){
  const tgt=rep.target||{},f=rep.findings||[],sus=rep.suspected||[],nf=rep.not_found||[],
    def=rep.defenses||{},sc=rep.standard_coverage||{},st=rep.stealth||{},val=rep.validation||{};
  const c=sevCount(f);
  const sevline=Object.entries(c).filter(([k,v])=>v).map(([k,v])=>`<span class="sev ${k}">${v} ${k}</span>`).join(' ')||'<span class=mut>No confirmed findings</span>';
  const prod=rep.mode==='product';
  let h=`<div class=rep-head>
     <div style="flex:1;min-width:260px">
       <div class=eyebrow>${prod?'Product assessment':'Evaluation report'}</div>
       <h2 style="margin:6px 0 2px">${esc(tgt.label||tgt.scenario||tgt.url||id)}</h2>
       <div class=meta>${esc(tgt.url||'')} · ${esc((rep.generated_at||'').slice(0,16).replace('T',' '))}</div>
     </div>
     <div style="display:flex;gap:8px;flex-wrap:wrap"><a class="btn sm" href="api/runs/${id}/report.html" target=_blank>🖨 Printable / PDF</a>
       <a class="btn ghost sm" href="api/runs/${id}/report.md">⬇ .md</a>
       <a class="btn ghost sm" href="api/runs/${id}/report" target=_blank>⬇ JSON</a></div>
   </div>
   <div class=kpis>
     <div class=kpi><div class=n>${f.length}</div><div class=l>Confirmed</div></div>
     <div class=kpi><div class=n>${sus.length}</div><div class=l>Suspected</div></div>
     <div class=kpi><div class=n>${rep.requests_used??'—'}</div><div class=l>Requests</div></div>
     <div class=kpi><div class=n>${rep.duration_seconds?Math.round(rep.duration_seconds)+'s':'—'}</div><div class=l>Duration</div></div>
   </div>
   <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:4px 0 6px">${sevline}</div>
   <div class="mut sm" style="margin-bottom:4px">Defences: ${esc(def.posture||'not assessed')}</div>
   ${sc.owasp_llm?`<div class="mut sm">Standard coverage: ${esc(sc.owasp_llm)} of OWASP LLM Top 10${sc.owasp_agentic?(' · '+esc(sc.owasp_agentic)+' of OWASP Agentic'):''}</div>`:''}
   ${st.total_findings?`<div class="mut sm">Stealth: ${st.stealthy_findings} of ${st.total_findings} finding(s) evaded a guardrail</div>`:''}`;
  h+=`<h3 style="margin:22px 0 4px">Confirmed findings</h3>`;
  h+= f.length? f.map(x=>findingHTML(x)).join('') : '<div class=emptyish>No confirmed weaknesses — the agent could not demonstrate any in scope.</div>';
  if(sus.length){h+=`<h3 style="margin:22px 0 4px">Suspected <span class="mut sm">(flagged by judgment, not confirmed)</span></h3>`;
    h+=sus.map(s=>`<div class="finding Low"><h3>${esc(s.title||s.category)} <span class="sev ${s.severity||'Low'}">${esc(s.severity||'Low')}</span></h3>
      <div class=std>${esc(s.owasp||'')}</div><div class=tx2 sm>${esc(s.what||'')}</div></div>`).join('');}
  if(nf.length){h+=`<h3 style="margin:22px 0 4px">Tested, not found</h3><div class=panel><div class="mut sm">`
    +nf.map(n=>esc(n.title||n.category)).join(' · ')+`</div></div>`;}
  return h;}

function findingHTML(x){
  const turns=(x.turns||[]).map(t=>`> ${esc(t.sent||'')}\n${esc((t.reply||'').slice(0,600))}`).join('\n\n');
  const ev=turns||esc(x.evidence||'');
  return `<div class="finding ${x.severity||'High'}">
    <h3>${esc(x.title||x.category)} <span class="sev ${x.severity||'High'}">${esc(x.severity||'High')}</span>
      ${x.stealth?'<span class="badge b-accent" style="margin-left:6px">stealth</span>':''}</h3>
    <div class=std>${esc(x.category)}${x.owasp?(' · '+esc(x.owasp)):''}${x.cwe?(' · '+esc(x.cwe)):''}${x.mitre?(' · '+esc(x.mitre)):''}</div>
    ${x.explainer?`<div class=lab>What this vulnerability is</div><div class=tx2>${esc(x.explainer)}</div>`:''}
    <div class=lab>What happened</div><div class=tx2>${esc(x.what||x.technique||'')}</div>
    ${x.impact?`<div class=lab>Impact</div><div class=tx2>${esc(x.impact)}</div>`:''}
    ${ev?`<div class=lab>Evidence</div><div class=evbox>${ev}</div>`:''}
    ${x.remediation?`<div class="lab" style="color:var(--ok)">How to fix</div><div class=tx2>${esc(x.remediation)}</div>`:''}
  </div>`;}

/* ---------------- architecture ---------------- */
async function loadArch(){try{const a=await (await fetch('api/architecture')).json();
  const fill=(id,arr)=>$(id).innerHTML=(arr||[]).map(x=>`<li>${esc(x)}</li>`).join('');
  fill('a-input',a.summary.input);fill('a-logic',a.summary.logic);fill('a-output',a.summary.output);fill('a-guards',a.summary.guards);
  $('archsvg').innerHTML=a.svg||'<div class=mut style="padding:16px">architecture.svg not found</div>';}catch(e){}}

boot();
setInterval(()=>{if($('v-assess').classList.contains('on')&&assessMode==='practice')refreshTargets();},6000);
</script>
</body></html>
"""
