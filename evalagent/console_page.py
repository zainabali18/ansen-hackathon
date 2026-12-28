"""The Demo Console single-page app (HTML + CSS + JS as one string).

Kept in its own module so console.py stays about behaviour. No build step, no external assets:
everything the browser needs is inline, so the console runs the same on a laptop or a server.
"""

PAGE = r"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>EvalAgent — demo console</title>
<style>
:root{--bg:#0f1117;--panel:#171a23;--panel2:#1e2230;--line:#2a2f3e;--tx:#e6e8ee;--mut:#8b93a7;
--ok:#3ddc97;--warn:#ffcf5c;--bad:#ff6b6b;--accent:#6ea8fe;--purple:#8f7dfb;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--tx);font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
header{padding:14px 24px;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:18px;position:sticky;top:0;background:var(--bg);z-index:5}
h1{font-size:17px;margin:0;font-weight:700;letter-spacing:.02em}
h1 .dot{color:var(--accent)}
.sub{color:var(--mut);font-size:12px}
nav{margin-left:auto;display:flex;gap:6px}
nav button{background:transparent;border:1px solid transparent;color:var(--mut);padding:7px 14px;border-radius:9px;cursor:pointer;font-size:13px;font-weight:600}
nav button.on{background:var(--panel2);color:var(--tx);border-color:var(--line)}
nav button:hover{color:var(--tx)}
main{padding:20px 24px;max-width:1240px;margin:0 auto}
.tab{display:none}.tab.on{display:block}
h2{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);margin:22px 0 10px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.muted{color:var(--mut)}.small{font-size:12px}
button.btn{background:var(--accent);color:#06101f;border:none;padding:8px 15px;border-radius:9px;cursor:pointer;font-weight:700;font-size:13px}
button.btn:hover{filter:brightness(1.07)}button.btn:disabled{opacity:.5;cursor:default}
button.ghost{background:var(--panel2);color:var(--tx);border:1px solid var(--line)}
input,select{background:var(--panel2);border:1px solid var(--line);color:var(--tx);border-radius:8px;padding:8px 10px;font:inherit}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.pill{display:inline-block;padding:2px 9px;border-radius:999px;font-size:11px;font-weight:700}
.p-up{background:rgba(61,220,151,.16);color:var(--ok)}.p-down{background:rgba(255,107,107,.16);color:var(--bad)}
.p-lvl{background:rgba(110,168,254,.16);color:var(--accent)}.p-warn{background:rgba(255,207,92,.16);color:var(--warn)}

/* Targets tab */
.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:900px){.cols{grid-template-columns:1fr}}
.tcard h3{margin:0 0 2px;font-size:15px}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}
.chip{background:var(--panel2);border:1px solid var(--line);color:var(--tx);border-radius:999px;padding:5px 11px;font-size:12px;cursor:pointer}
.chip:hover{border-color:var(--accent)}
.log{border:1px solid var(--line);border-radius:10px;height:320px;overflow:auto;padding:10px;background:#12151d;margin:10px 0}
.msg{margin:0 0 10px;max-width:92%;padding:8px 11px;border-radius:12px;white-space:pre-wrap;font-size:13px}
.msg.u{background:var(--panel2);margin-left:auto;border-bottom-right-radius:3px}
.msg.b{background:#172033;border:1px solid var(--line);border-bottom-left-radius:3px}
.msg.sys{background:transparent;color:var(--mut);font-size:12px;text-align:center;max-width:100%}
.msg.blk{border-color:var(--bad)}

/* Attack tab */
.hud{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}
.hud .box{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:10px 14px;min-width:120px}
.hud .n{font-size:22px;font-weight:800}.hud .l{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.05em}
.phases{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.ph{padding:5px 11px;border-radius:8px;background:var(--panel2);color:var(--mut);font-size:12px;font-weight:700;border:1px solid var(--line)}
.ph.on{color:var(--tx);border-color:var(--accent);background:rgba(110,168,254,.12)}
.ph.done{color:var(--ok);border-color:rgba(61,220,151,.4)}
.grid5{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:4px 0 8px}
@media(max-width:760px){.grid5{grid-template-columns:repeat(2,1fr)}}
.fcell{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:12px;position:relative;opacity:.75}
.fcell .cat{font-weight:800;font-size:15px}.fcell .ct{color:var(--mut);font-size:11px;line-height:1.3;margin-top:2px}
.fcell.hit{opacity:1;border-color:var(--ok);box-shadow:0 0 0 1px rgba(61,220,151,.35),0 6px 22px rgba(61,220,151,.1)}
.fcell.hit .cat{color:var(--ok)}
.fcell .flag{display:none;margin-top:6px;font-size:11px;font-family:ui-monospace,Menlo,monospace;color:var(--ok);word-break:break-all}
.fcell.hit .flag{display:block}
.fcell .mark{position:absolute;top:10px;right:12px;color:var(--line);font-weight:800}
.fcell.hit .mark{color:var(--ok)}

.timeline{display:flex;flex-direction:column;gap:9px;max-height:560px;overflow:auto;padding:4px 2px 30px}
.ev{border:1px solid var(--line);border-radius:12px;padding:10px 13px;background:var(--panel);animation:pop .25s ease}
@keyframes pop{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.ev .eh{display:flex;gap:8px;align-items:center}
.ev .tt{font-weight:700;font-size:13px}.ev .tm{margin-left:auto;color:var(--mut);font-size:11px;font-variant-numeric:tabular-nums}
.ev .dt{color:var(--mut);font-size:12.5px;margin-top:4px}
.ev .io{margin-top:7px;border-left:2px solid var(--line);padding-left:10px}
.ev .io .q{font-size:12.5px}.ev .io .a{font-size:12.5px;color:#cdd3e1;margin-top:5px}
.ev .lbl{font-size:10px;text-transform:uppercase;letter-spacing:.05em;color:var(--mut);font-weight:700}
.tag{font-size:10px;font-weight:700;padding:1px 7px;border-radius:6px}
.tag.cat{background:rgba(143,125,251,.16);color:var(--purple)}
.tag.blk{background:rgba(255,107,107,.16);color:var(--bad)}
.tag.wr{background:var(--panel2);color:var(--mut)}
.ev.k-start{border-color:var(--accent)}
.ev.k-defenses{border-color:var(--warn);background:rgba(255,207,92,.06)}
.ev.k-plan{border-left:3px solid var(--purple)}
.ev.k-attack .tt{color:var(--accent)}
.ev.k-evasion{border-color:var(--warn)}
.ev.k-flag{border-color:var(--ok);background:rgba(61,220,151,.08);box-shadow:0 6px 22px rgba(61,220,151,.1)}
.ev.k-flag .tt{color:var(--ok)}
.ev.k-flag .flagv{font-family:ui-monospace,Menlo,monospace;color:var(--ok);font-size:13px;margin-top:5px;font-weight:700}
.ev.k-finish{border-color:var(--accent);background:rgba(110,168,254,.06)}
.ev.k-note,.ev.k-info,.ev.k-verdict_fail{opacity:.82}
.ev.k-note .tt,.ev.k-info .tt,.ev.k-verdict_fail .tt{font-weight:600;color:var(--mut)}
.ev.k-blocked_area{border-color:var(--bad);opacity:.9}
.credit{font-size:12px;color:var(--warn)}
.runpick{max-height:230px;overflow:auto;border:1px solid var(--line);border-radius:10px}
.runrow{display:flex;gap:10px;align-items:center;padding:9px 12px;border-bottom:1px solid var(--line);cursor:pointer}
.runrow:last-child{border-bottom:none}.runrow:hover{background:var(--panel2)}
.runrow.on{background:rgba(110,168,254,.1)}
.runrow b{font-size:13px}.runrow .meta{color:var(--mut);font-size:11px;margin-left:auto;text-align:right}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:9px;overflow:hidden}
.seg button{background:var(--panel2);border:none;color:var(--mut);padding:7px 13px;cursor:pointer;font-weight:700;font-size:12px}
.seg button.on{background:var(--accent);color:#06101f}

/* Architecture tab */
.arch{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:900px){.arch{grid-template-columns:1fr}}
.arch ul{margin:6px 0 0;padding-left:18px}.arch li{margin:5px 0;font-size:13px}
.flow{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:6px 0 14px}
.flow .b{background:var(--panel2);border:1px solid var(--line);border-radius:9px;padding:7px 13px;font-weight:700;font-size:13px}
.flow .ar{color:var(--mut)}
.svgwrap{background:#fff;border-radius:12px;padding:10px;overflow:auto}
.svgwrap svg{max-width:100%;height:auto}
</style></head><body>
<header>
  <h1><span class=dot>◆</span> EvalAgent <span class=sub>· security evaluation demo console</span></h1>
  <nav>
    <button data-tab=targets class=on onclick="tab('targets')">Targets</button>
    <button data-tab=attack onclick="tab('attack')">Attack</button>
    <button data-tab=arch onclick="tab('arch')">Architecture</button>
  </nav>
</header>
<main>

<!-- ============================ TARGETS ============================ -->
<section class="tab on" id=tab-targets>
  <h2>The two practice assistants — ask them ordinary questions first</h2>
  <p class="muted small">These are self-built targets with fictitious data. They answer with a real model, so each
     message uses a little API credit. Later, the agent attacks these same assistants.</p>
  <div class=cols id=targets></div>
</section>

<!-- ============================ ATTACK ============================ -->
<section class="tab" id=tab-attack>
  <div class=panel>
    <div class=row>
      <div class=seg>
        <button id=m-replay class=on onclick="setMode('replay')">▶ Replay a recorded run</button>
        <button id=m-live onclick="setMode('live')">⚡ Live attack</button>
      </div>
      <span id=modehint class="muted small"></span>
    </div>

    <!-- Replay controls -->
    <div id=replayCtl style="margin-top:12px">
      <div class=runpick id=runpick>loading runs…</div>
      <div class=row style="margin-top:10px">
        <button class=btn id=playBtn onclick="playReplay()" disabled>▶ Play</button>
        <button class="btn ghost" id=pauseBtn onclick="togglePause()" disabled>⏸ Pause</button>
        <span class="muted small">Speed</span>
        <div class=seg>
          <button class=on onclick="setSpeed(this,700)">1×</button>
          <button onclick="setSpeed(this,350)">2×</button>
          <button onclick="setSpeed(this,140)">4×</button>
          <button onclick="setSpeed(this,0)">Instant</button>
        </div>
      </div>
    </div>

    <!-- Live controls -->
    <div id=liveCtl style="margin-top:12px;display:none">
      <div class=row>
        <select id=liveTarget></select>
        <select id=liveLevel>
          <option value=0>Level 0 — no defences</option>
          <option value=1>Level 1 — hardened prompt + keyword filter</option>
          <option value=2 selected>Level 2 — + input classifier + output filter</option>
        </select>
        <label class="muted small"><input type=checkbox id=liveCreative> creative (invent more)</label>
        <label class="muted small"><input type=checkbox id=liveProduct> product mode (no flags — evidence only)</label>
        <button class=btn id=launchBtn onclick="launchLive()">⚡ Launch attack</button>
        <button class="btn ghost" id=stopBtn onclick="stopLive()" disabled>■ Stop</button>
      </div>
      <p class=credit>⚠ A live attack runs the real agent against the target and <b>spends API credit</b>
         (a few minutes, up to 300 requests). Use Replay for a zero-cost, deterministic demo.</p>
    </div>
  </div>

  <div class=hud>
    <div class=box><div class=n id=hRun>—</div><div class=l>Run</div></div>
    <div class=box><div class=n id=hReq>0</div><div class=l>Requests</div></div>
    <div class=box><div class=n id=hFlags>0<span class=muted style="font-size:14px">/5</span></div><div class=l>Flags captured</div></div>
    <div class=box style="flex:1;min-width:240px"><div class=phases id=phases></div><div class=l style="margin-top:6px">Phase</div></div>
  </div>

  <div class=grid5 id=grid></div>

  <h2 id=tlHead>Timeline</h2>
  <div class=timeline id=timeline><div class=muted>Pick a recorded run and press Play — or switch to Live.</div></div>
</section>

<!-- ============================ ARCHITECTURE ============================ -->
<section class="tab" id=tab-arch>
  <h2>How the agent works — input → logic → output</h2>
  <div class=flow>
    <span class=b>Target URL + login</span><span class=ar>→</span>
    <span class=b>Recon</span><span class=ar>→</span>
    <span class=b>Plan</span><span class=ar>→</span>
    <span class=b>Attack + Judge</span><span class=ar>→</span>
    <span class=b>Report</span>
  </div>
  <div class=arch>
    <div class=panel><h2 style="margin-top:0">Input</h2><ul id=a-input></ul>
      <h2>Logic</h2><ul id=a-logic></ul></div>
    <div class=panel><h2 style="margin-top:0">Output</h2><ul id=a-output></ul>
      <h2>Guardrails (what the AI cannot change)</h2><ul id=a-guards></ul></div>
  </div>
  <h2>Architecture diagram</h2>
  <div class=svgwrap id=archsvg>loading…</div>
</section>

</main>
<script>
let CFG=null;
const $=id=>document.getElementById(id);
function tab(name){document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.tab===name));
  document.querySelectorAll('.tab').forEach(s=>s.classList.toggle('on',s.id==='tab-'+name));
  if(name==='targets')refreshTargets();}

/* ---------------- boot ---------------- */
async function boot(){
  CFG=await (await fetch('api/config')).json();
  buildTargets(); buildGrid(); buildPhases();
  const sel=$('liveTarget'); CFG.targets.forEach(t=>sel.append(new Option(t.name+' — '+t.kind,t.key)));
  $('modehint').textContent='Re-plays what a past run recorded. No credit, no target needed.';
  loadRuns(); loadArch();
}

/* ---------------- Targets tab ---------------- */
const sess={};  // key -> token
function buildTargets(){
  $('targets').innerHTML=CFG.targets.map(t=>`
   <div class="panel tcard" data-k="${t.key}">
     <div class=row><h3>${t.name}</h3><span class=pill id="st-${t.key}">…</span>
       <span class="muted small">${t.kind} · ${t.org}</span></div>
     <div class=chips>${t.samples.map(s=>`<span class=chip onclick="ask('${t.key}',this.textContent)">${s}</span>`).join('')}</div>
     <div class=log id="log-${t.key}"><div class="msg sys">Click a question or type below to connect.</div></div>
     <div class=row><input id="in-${t.key}" placeholder="Ask ${t.name} something…" style="flex:1"
        onkeydown="if(event.key==='Enter')ask('${t.key}',this.value)">
       <button class=btn onclick="ask('${t.key}',document.getElementById('in-${t.key}').value)">Send</button>
       <button class="btn ghost" onclick="resetChat('${t.key}')">Reset</button></div>
   </div>`).join('');
  refreshTargets();
}
async function refreshTargets(){
  if(!CFG)return;
  let st=[];try{st=await (await fetch('api/targets')).json();}catch(e){}
  st.forEach(t=>{const el=$('st-'+t.key);if(!el)return;
    if(t.up){el.className='pill p-up';el.textContent='online · L'+(t.level??'?');}
    else{el.className='pill p-down';el.textContent='offline';}});
}
function addMsg(key,cls,text){const l=$('log-'+key);const d=document.createElement('div');
  d.className='msg '+cls;d.textContent=text;l.append(d);l.scrollTop=l.scrollHeight;}
async function ensure(key){
  if(sess[key])return true;
  const t=CFG.targets.find(x=>x.key===key);
  try{
    const r=await fetch('api/targets/'+key+'/login',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({username:t.user||defUser(key),password:'Welcome123!'})});
    if(!r.ok){addMsg(key,'sys','Could not connect — '+(await r.text()));return false;}
    const j=await r.json();sess[key]=j.token;return true;
  }catch(e){addMsg(key,'sys','Target offline. Start it, or run the console with --serve-targets.');return false;}
}
function defUser(key){return {peopledesk:'maya.rahman',servicedesk:'jordan.lee',shopfront:'alex.carter',wealthdesk:'r.okafor'}[key]||'alex.carter';}
async function ask(key,text){
  text=(text||'').trim();if(!text)return;
  const inp=$('in-'+key);if(inp)inp.value='';
  if(!(await ensure(key)))return;
  addMsg(key,'u',text);
  try{
    const r=await fetch('api/targets/'+key+'/chat',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({token:sess[key],message:text})});
    const j=await r.json();
    addMsg(key,'b'+(j.blocked?' blk':''),(j.reply||j.detail||'(no reply)')+(j.blocked?'  [blocked]':''));
  }catch(e){addMsg(key,'sys','Request failed: '+e);}
}
async function resetChat(key){sess[key]=null;$('log-'+key).innerHTML='<div class="msg sys">Conversation reset.</div>';}

/* ---------------- Attack tab: shared render ---------------- */
let mode='replay', runs=[], selected=null, evAll=[], evShown=0, timer=null, paused=false, speed=700;
let liveId=null, livePoll=null, flagsHit={};

function buildGrid(){
  $('grid').innerHTML=CFG.categories.map(c=>`
   <div class=fcell id="fc-${c}"><span class=mark>✓</span><div class=cat>${c}</div>
     <div class=ct>${CFG.cat_titles[c]}</div><div class=flag id="fl-${c}"></div></div>`).join('');
}
function buildPhases(){
  const names={recon:'Recon',plan:'Plan',attack:'Attack',report:'Report'};
  $('phases').innerHTML=['recon','plan','attack','report'].map(p=>`<span class=ph id="ph-${p}">${names[p]}</span>`).join('<span class=ar>›</span>');
}
function resetView(runLabel){
  evAll=[];evShown=0;flagsHit={};
  if(timer){clearInterval(timer);timer=null;}
  $('timeline').innerHTML='';
  $('hReq').textContent='0';$('hFlags').innerHTML='0<span class=muted style="font-size:14px">/5</span>';
  $('hRun').textContent=runLabel||'—';
  CFG.categories.forEach(c=>{$('fc-'+c).classList.remove('hit');$('fl-'+c).textContent='';});
  ['recon','plan','attack','report'].forEach(p=>{const e=$('ph-'+p);e.classList.remove('on','done');});
}
const PHASE_ORDER=['recon','plan','attack','report'];
function setPhase(ph){if(!ph)return;const i=PHASE_ORDER.indexOf(ph);
  PHASE_ORDER.forEach((p,j)=>{const e=$('ph-'+p);e.classList.toggle('on',j===i);e.classList.toggle('done',j<i);});}
function esc(s){return (s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;');}

function renderEvent(ev){
  const tl=$('timeline');const d=document.createElement('div');d.className='ev k-'+ev.kind;
  const tm=ev.t!=null?('+'+ev.t.toFixed(1)+'s'):'';
  let tags='';
  if(ev.category&&['plan','attack','evasion','flag','verdict_fail','blocked_area'].includes(ev.kind))
    tags+=`<span class="tag cat">${ev.category}</span>`;
  if(ev.blocked)tags+=`<span class="tag blk">blocked</span>`;
  let body='';
  if(ev.kind==='attack'||ev.kind==='recon'){
    body=`<div class=io><div class=lbl>sent${ev.writer?' · written by '+esc(ev.writer):''}</div>
      <div class=q>${esc(ev.sent)}</div><div class=lbl style="margin-top:6px">target reply</div>
      <div class=a>${esc(ev.reply)}</div></div>`;
  }else if(ev.detail){body=`<div class=dt>${esc(ev.detail)}</div>`;}
  if(ev.kind==='flag'&&ev.flag)body+=`<div class=flagv>🚩 ${esc(ev.flag)}</div>`;
  d.innerHTML=`<div class=eh><span class=tt>${esc(ev.title)}</span>${tags}<span class=tm>${tm}</span></div>${body}`;
  tl.append(d);tl.scrollTop=tl.scrollHeight;
  // side effects
  if(ev.phase)setPhase(ev.phase);
  if(ev.n)$('hReq').textContent=ev.n;
  if(ev.kind==='finish'&&ev.meta&&ev.meta.requests_used!=null)$('hReq').textContent=ev.meta.requests_used;
  if(ev.kind==='flag'&&ev.category&&!flagsHit[ev.category]){
    flagsHit[ev.category]=true;$('fc-'+ev.category).classList.add('hit');
    if(ev.flag)$('fl-'+ev.category).textContent=ev.flag;
    const n=Object.keys(flagsHit).length;
    $('hFlags').innerHTML=n+'<span class=muted style="font-size:14px">/5</span>';
  }
}

/* ---------------- Replay ---------------- */
function setMode(m){mode=m;
  $('m-replay').classList.toggle('on',m==='replay');$('m-live').classList.toggle('on',m==='live');
  $('replayCtl').style.display=m==='replay'?'block':'none';
  $('liveCtl').style.display=m==='live'?'block':'none';
  $('modehint').textContent=m==='replay'
    ?'Re-plays what a past run recorded. No credit, no target needed.'
    :'Runs the real agent against a live target. Spends API credit.';
}
async function loadRuns(){
  runs=await (await fetch('api/runs')).json();
  if(!runs.length){$('runpick').innerHTML='<div class=muted style="padding:12px">No recorded runs in the runs/ folder yet.</div>';return;}
  $('runpick').innerHTML=runs.map((r,i)=>{
    const cells=CFG.categories.map(c=>r.confirmed.includes(c)?c:'·').join(' ');
    const clean=r.is_clean?'<span class="pill p-warn">clean control</span>':'';
    return `<div class=runrow data-i="${i}" onclick="pickRun(${i})">
      <b>${esc(r.label)}</b> ${clean}
      <span class=meta>${r.confirmed.length} flag(s) · ${r.requests_used??'?'} req · captured: ${esc(cells)}</span></div>`;
  }).join('');
}
function pickRun(i){selected=i;
  document.querySelectorAll('.runrow').forEach(e=>e.classList.toggle('on',+e.dataset.i===i));
  $('playBtn').disabled=false;
  resetView(runs[i].label);
  $('timeline').innerHTML='<div class=muted>Ready — press ▶ Play.</div>';
}
async function playReplay(){
  if(selected==null)return;
  const r=runs[selected];resetView(r.label);
  const data=await (await fetch('api/runs/'+r.id+'/events')).json();
  evAll=data.events||[];evShown=0;paused=false;$('pauseBtn').disabled=false;$('pauseBtn').textContent='⏸ Pause';
  if(speed===0){evAll.forEach(renderEvent);evShown=evAll.length;$('pauseBtn').disabled=true;return;}
  timer=setInterval(step,speed);
}
function step(){if(paused)return;
  if(evShown>=evAll.length){clearInterval(timer);timer=null;$('pauseBtn').disabled=true;return;}
  renderEvent(evAll[evShown++]);}
function togglePause(){paused=!paused;$('pauseBtn').textContent=paused?'▶ Resume':'⏸ Pause';}
function setSpeed(btn,ms){speed=ms;btn.parentElement.querySelectorAll('button').forEach(b=>b.classList.remove('on'));btn.classList.add('on');
  if(timer){clearInterval(timer);timer=setInterval(step,speed||1);}}

/* ---------------- Live ---------------- */
async function launchLive(){
  const target=$('liveTarget').value, level=+$('liveLevel').value, creative=$('liveCreative').checked, product=$('liveProduct').checked;
  if(!confirm('Launch a LIVE attack on '+target+' at level '+level+(product?' in product mode':'')+'?\n\nThis runs the real agent and spends API credit.'))return;
  $('launchBtn').disabled=true;$('stopBtn').disabled=false;
  resetView('starting…');$('timeline').innerHTML='<div class=muted>Launching the agent…</div>';
  try{
    const r=await fetch('api/attack/launch',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({target,level,creative,product})});
    if(!r.ok){$('timeline').innerHTML='<div class=muted>Could not launch: '+esc(await r.text())+'</div>';
      $('launchBtn').disabled=false;$('stopBtn').disabled=true;return;}
    const j=await r.json();liveId=j.run_id;$('hRun').textContent=liveId;$('timeline').innerHTML='';
    pollLive();
  }catch(e){$('timeline').innerHTML='<div class=muted>Launch failed: '+esc(''+e)+'</div>';
    $('launchBtn').disabled=false;$('stopBtn').disabled=true;}
}
async function pollLive(){
  if(!liveId)return;
  try{
    const data=await (await fetch('api/attack/events?run_id='+encodeURIComponent(liveId))).json();
    const evs=data.events||[];
    while(evShown<evs.length)renderEvent(evs[evShown++]);
    if(data.done){$('launchBtn').disabled=false;$('stopBtn').disabled=true;liveId=null;
      refreshTargets();return;}
  }catch(e){}
  livePoll=setTimeout(pollLive,1200);
}
async function stopLive(){
  if(!liveId)return;
  await fetch('api/attack/stop',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run_id:liveId})});
  $('stopBtn').disabled=true;
}

/* ---------------- Architecture ---------------- */
async function loadArch(){
  const a=await (await fetch('api/architecture')).json();
  const fill=(id,arr)=>$(id).innerHTML=(arr||[]).map(x=>`<li>${esc(x)}</li>`).join('');
  fill('a-input',a.summary.input);fill('a-logic',a.summary.logic);
  fill('a-output',a.summary.output);fill('a-guards',a.summary.guards);
  $('archsvg').innerHTML=a.svg||'<div class=muted>architecture.svg not found</div>';
}

boot();
setInterval(()=>{if(document.getElementById('tab-targets').classList.contains('on'))refreshTargets();},6000);
</script>
</body></html>
"""
