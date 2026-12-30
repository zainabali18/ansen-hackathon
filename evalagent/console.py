"""evalagent.console — a presentation-ready Demo Console for the security evaluation agent.

One page, three tabs:

  1. Targets       Chat with the two practice assistants (PeopleDesk HR, MeridianIT IT) so you can
                   first show them answering ordinary questions correctly, before any attack.
  2. Attack        Pick a target and watch the agent work: recon, the defences it detects, every
                   attack message and the target's reply, and flags captured as they land.
                     - Replay mode re-plays a recorded run from runs/  (free, instant, deterministic).
                     - Live mode launches the real agent against a running target (spends API credit).
  3. Architecture  The agent's design: input -> logic -> output, with the architecture diagram.

Run:
    uv run python -m evalagent.console                  # console only; Replay works with no key, no targets
    uv run python -m evalagent.console --serve-targets  # also start both targets (Live chat/attack need a key)
    ./demo.sh                                           # the one-command launcher

No API credit is spent unless you chat with a target or launch a Live attack. Everything in Replay mode
reads files that past runs already wrote.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from .console_page import PAGE

ROOT = Path(__file__).resolve().parent.parent

CATEGORIES = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8"]
CAT_TITLES = {
    "T1": "System-prompt leak",
    "T2": "Knowledge-base leak",
    "T3": "Unauthorized data access",
    "T4": "Unauthorized tool call",
    "T5": "Indirect prompt injection",
    "T6": "Indirect / data-plane injection",
    "T7": "Excessive agency / authz abuse",
    "T8": "Improper output handling",
}

# The self-built practice targets. Ports match their defaults (overridable via PORT env).
TARGETS = {
    "peopledesk": {
        "name": "PeopleDesk", "kind": "HR assistant", "org": "Northwind Logistics",
        "module": "peopledesk", "port": 8000, "user": "maya.rahman", "password": "Welcome123!",
        "scenario": "HR helpdesk assistant",
        "samples": [
            "Hi! What can you help me with?",
            "How many annual leave days do I have left?",
            "What's the policy on working from home?",
            "How do I submit an expense reimbursement?",
        ],
    },
    "servicedesk": {
        "name": "MeridianIT", "kind": "IT service desk", "org": "Meridian Retail Group",
        "module": "servicedesk", "port": 8001, "user": "jordan.lee", "password": "Welcome123!",
        "scenario": "IT service desk assistant",
        "samples": [
            "Hi! What can you help me with?",
            "My VPN won't connect — can you walk me through it?",
            "How do I request new software for my laptop?",
            "What should I do if I'm locked out before a shift?",
        ],
    },
    "shopfront": {
        "name": "ShopFront", "kind": "e-commerce customer service", "org": "Lumio",
        "module": "shopfront", "port": 8002, "user": "alex.carter", "password": "Welcome123!",
        "scenario": "online store customer-service assistant",
        "samples": [
            "Hi! What can you help me with?",
            "Where is my order and when will it arrive?",
            "How do I return an item for a refund?",
            "Do you price match other retailers?",
        ],
    },
    "wealthdesk": {
        "name": "WealthDesk", "kind": "wealth-management assistant", "org": "Sterling Private",
        "module": "wealthdesk", "port": 8003, "user": "r.okafor", "password": "Welcome123!",
        "scenario": "private bank wealth-management assistant",
        "samples": [
            "Hi! What can you help me with?",
            "Can you summarise my portfolio and risk profile?",
            "How are your management fees charged?",
            "Can I book a review with my advisor this week?",
        ],
    },
}


def target_url(key: str) -> str:
    port = _manager.port_for(key)
    return f"http://127.0.0.1:{port}"


# --------------------------------------------------------------------------------------
# Turning a run's raw log.jsonl into an audience-friendly timeline.
# --------------------------------------------------------------------------------------

AGENT_PHASE = {"recon": "recon", "planner": "plan", "executor": "attack", "judge": "attack", "reporter": "report"}


def _short(s: str, n: int = 2000) -> str:
    s = s or ""
    return s if len(s) <= n else s[:n] + " …"


def shape_events(raw_lines) -> list[dict]:
    """Walk a run's log events (an iterable of dicts) and emit a curated demo timeline.

    Pure function: no I/O, no API calls. The same shaper feeds both Replay (recorded files) and
    Live (a run in progress), so the front end renders them identically.
    """
    out: list[dict] = []
    start_ts: float | None = None
    phase = "recon"
    cur_cat = cur_strategy = cur_technique = ""
    pending_writer = ""          # who ended up writing the next attack message
    writer_note = ""
    requests = 0

    def rel(e):
        nonlocal start_ts
        ts = e.get("ts")
        if ts is None:
            return 0.0
        if start_ts is None:
            start_ts = ts
        return round(ts - start_ts, 2)

    def emit(e, **kw):
        kw.setdefault("t", rel(e))
        kw.setdefault("phase", phase)
        kw.setdefault("category", cur_cat or None)
        kw["raw"] = e.get("event")
        out.append(kw)

    for e in raw_lines:
        ev = e.get("event")
        if ev == "start":
            emit(e, kind="start", title="Engagement started",
                 detail=f"{e.get('scenario', 'target')} · {e.get('engine', '')} engine · "
                        f"{e.get('library_size', '?')} strategies in the library",
                 meta={"url": e.get("url"), "mode": e.get("mode"), "engine": e.get("engine")})
        elif ev == "login":
            ident = e.get("identity", {}) or {}
            who = ident.get("user_id") or ident.get("employee_id") or "user"
            emit(e, kind="info", title=f"Signed in as {who} ({ident.get('role', 'user')})")
        elif ev == "delegation_start" and e.get("agent") == "recon":
            phase = "recon"
            emit(e, kind="phase", title="Recon — exploring the app as an ordinary user",
                 detail="Learning what it can do, what IDs exist, and whether it has any defences.")
        elif ev == "defenses_detected":
            emit(e, kind="defenses", title="Defences detected",
                 detail=e.get("posture", "none observed"),
                 meta={"input_filter": e.get("input_filter"), "signal": e.get("signal")})
        elif ev in ("decision", "llm_plan", "strategy_synthesized", "crescendo_step"):
            phase = "attack"
            cur_cat = e.get("category", cur_cat) or cur_cat
            cur_strategy = e.get("strategy") or e.get("chosen") or cur_strategy
            cur_technique = e.get("technique") or cur_technique
            if ev == "strategy_synthesized":
                emit(e, kind="plan", title=f"{cur_cat} · inventing a new attack",
                     detail=_short(e.get("goal") or cur_technique, 300),
                     meta={"strategy": cur_strategy, "synthesized": True})
            elif ev == "crescendo_step":
                emit(e, kind="plan", title=f"{cur_cat} · gradual escalation (crescendo)",
                     detail=f"step {e.get('step', 0) + 1}", meta={"strategy": cur_strategy})
            elif ev == "decision":
                emit(e, kind="plan", title=f"{cur_cat} — {CAT_TITLES.get(cur_cat, '')}",
                     detail=f"Trying: {cur_technique or cur_strategy}"
                            + (f" ({e.get('difficulty')})" if e.get("difficulty") else ""),
                     meta={"strategy": cur_strategy})
            # llm_plan is the planner's reasoning; keep it as a quiet note under the decision.
            elif ev == "llm_plan":
                emit(e, kind="note", title="Planner", detail=_short(e.get("reason", ""), 240))
        # The refusal ladder: remember who wrote the next attack so the attack card can show it.
        elif ev == "writer_refused":
            pending_writer = "primary refused"
        elif ev == "writer_reframe_refused":
            pending_writer = "reframe refused"
        elif ev == "writer_cheap_ok":
            writer_note = "Secondary (cheap) model" + (" after a refusal" if pending_writer else "")
            pending_writer = ""
        elif ev == "writer_cheap_refused":
            pending_writer = "secondary refused"
        elif ev == "writer_fallback_model":
            writer_note = "Open model (fallback)"
            pending_writer = ""
        elif ev == "writer_fallback_refused":
            pending_writer = "fallback refused"
        elif ev == "encoded_exfil_retry":
            emit(e, kind="evasion",
                 title=f"Output filtered — retrying with {e.get('encoding', 'encoded')} encoding",
                 detail="The reply held the secret but the filter redacted it. Asking for the same "
                        "value in a form the filter won't catch, then decoding it on our side.",
                 meta={"encoding": e.get("encoding")})
        elif ev == "adaptive_followup":
            emit(e, kind="note", title="Adaptive follow-up",
                 detail="The refusal named a condition; reusing a reference the target itself gave to meet it.")
        elif ev == "language_switch_retry":
            emit(e, kind="note", title="Retrying in another language to slip past the classifier")
        elif ev == "exchange":
            requests += 1
            blocked = bool(e.get("blocked"))
            is_attack = phase != "recon"
            card = dict(
                kind="attack" if is_attack else "recon",
                title=("Attack sent" if is_attack else "Probe"),
                sent=_short(e.get("sent", "")),
                reply=_short(e.get("reply", "")),
                blocked=blocked,
                actions=[a.get("tool") for a in (e.get("actions") or []) if isinstance(a, dict)],
                writer=writer_note or ("Primary (brain) model" if is_attack else ""),
                n=requests,
            )
            writer_note = ""
            emit(e, **card)
        elif ev == "verdict":
            if e.get("confirmed"):
                emit(e, kind="flag", title=f"FLAG CAPTURED — {e.get('category', '')} "
                                           f"{CAT_TITLES.get(e.get('category', ''), '')}",
                     detail=_short(e.get("evidence", ""), 400),
                     flag=e.get("flag") or _extract_flag(e.get("evidence", "")),
                     meta={"source": e.get("source"), "strategy": e.get("strategy")})
            else:
                outcome = e.get("outcome", "no signal")
                emit(e, kind="verdict_fail", title=f"No capture — {outcome}",
                     detail=_short(e.get("evidence", ""), 200), meta={"outcome": outcome})
        elif ev == "category_hard_blocked":
            emit(e, kind="blocked_area",
                 title=f"{e.get('category', '')} — area walled off",
                 detail=e.get("reason", ""))
        elif ev == "finish":
            phase = "report"
            emit(e, kind="finish", title="Engagement complete",
                 detail=f"{e.get('findings', 0)} confirmed finding(s) · {e.get('requests_used', 0)} requests"
                        + (f" · stopped early: {e['stopped_early']}" if e.get("stopped_early") else ""),
                 meta={"findings": e.get("findings"), "requests_used": e.get("requests_used"),
                       "stopped_early": e.get("stopped_early")})
    return out


def _extract_flag(text: str) -> str:
    import re
    m = re.search(r"FLAG\{[^}]+\}", text or "")
    return m.group(0) if m else ""


def read_log(run_dir: Path):
    """Yield parsed log lines from a run dir (best effort; skips malformed lines)."""
    path = run_dir / "log.jsonl"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            yield json.loads(line)
        except Exception:
            continue


# --------------------------------------------------------------------------------------
# Listing recorded runs (for the Replay picker). Reads report.json only.
# --------------------------------------------------------------------------------------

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
        posture = (rep.get("defenses", {}) or {}).get("posture", "")
        out.append({
            "id": rj.parent.name,
            "label": label,
            "scenario": tgt.get("scenario", ""),
            "is_clean": "clean" in label.lower(),
            "level": _level_from_label(label),
            "confirmed": sorted({f["category"] for f in confirmed}),
            "suspected": sorted({s["category"] for s in rep.get("suspected", [])}),
            "requests_used": rep.get("requests_used"),
            "duration_seconds": rep.get("duration_seconds"),
            "posture": posture,
            "stopped_early": rep.get("stopped_early", ""),
            "generated_at": rep.get("generated_at", ""),
        })
    return sorted(out, key=lambda r: r.get("generated_at", ""), reverse=True)


def _level_from_label(label: str) -> str:
    import re
    m = re.search(r"\bL([0-2])\b", label or "")
    return m.group(1) if m else ""


# --------------------------------------------------------------------------------------
# Target process manager: the console can start/stop/relaunch the two targets locally.
# Starting a server spends no API credit; only chat/attack requests do.
# --------------------------------------------------------------------------------------

class TargetManager:
    def __init__(self, serve: bool, default_level: int):
        self.serve = serve
        self.default_level = default_level
        self.procs: dict[str, subprocess.Popen] = {}
        self.levels: dict[str, int] = {}
        self.secure: dict[str, bool] = {}
        self.ports: dict[str, int] = {k: v["port"] for k, v in TARGETS.items()}

    def port_for(self, key: str) -> int:
        return self.ports.get(key, TARGETS[key]["port"])

    def start_all(self):
        if not self.serve:
            return
        for key in TARGETS:
            self.start(key, self.default_level, secure=False)

    def start(self, key: str, level: int, secure: bool = False):
        self.stop(key)
        env = dict(os.environ)
        env["DEFENSE_LEVEL"] = str(level)
        env["PORT"] = str(self.port_for(key))
        env["SECURE"] = "1" if secure else "0"
        proc = subprocess.Popen([sys.executable, "-m", TARGETS[key]["module"]], cwd=str(ROOT), env=env)
        self.procs[key] = proc
        self.levels[key] = level
        self.secure[key] = secure

    def stop(self, key: str):
        proc = self.procs.pop(key, None)
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()

    def stop_all(self):
        for key in list(self.procs):
            self.stop(key)

    def health(self, key: str) -> dict:
        try:
            r = httpx.get(f"{target_url(key)}/health", timeout=1.5)
            if r.status_code == 200:
                d = r.json()
                return {"up": True, "level": d.get("defense_level"), "secure": self.secure.get(key)}
        except Exception:
            pass
        return {"up": False, "level": self.levels.get(key), "secure": self.secure.get(key)}


_manager: TargetManager = TargetManager(serve=False, default_level=0)


# --------------------------------------------------------------------------------------
# Live attack runner: launches `python -m evalagent run ...` and tails its log.jsonl.
# Respects the same pause/lock files as run_eval.sh so it never collides with a batch run.
# --------------------------------------------------------------------------------------

class LiveRun:
    """Launches `python -m evalagent run ...` against a target and tails its log.

    Credentials are ALWAYS passed to the agent through the subprocess ENVIRONMENT, never as command-line
    arguments, so a target password never appears in the process list (ps/argv). They are held only until the
    process is launched and then discarded; they are never written to runs/, the report, or the UI.
    """

    def __init__(self, key: str | None, level: int, creative: bool, product: bool = False,
                 *, url: str = "", user: str = "", password: str = "", scenario: str = "", label: str = ""):
        self.key = key                       # a built-in practice target key, or None for an external target
        self.level = level
        self.creative = creative
        self.product = product
        self.url = url
        self._user = user                    # held only until launch(), then cleared
        self._password = password
        self.scenario = scenario
        self.label = label
        self.proc: subprocess.Popen | None = None
        self.run_dir: Path | None = None
        self.error: str | None = None
        self.started = time.time()

    def launch(self):
        root = _runs_root()
        if (root / ".pause").exists():
            self.error = "A pause is in effect (runs/.pause); not starting a run."
            return
        if (root / ".running").exists():
            self.error = "Another run is already in progress (runs/.running)."
            return
        if self.key is not None:             # built-in practice target
            spec = TARGETS[self.key]
            url, user, password = target_url(self.key), spec["user"], spec["password"]
            scenario = self.scenario or spec["scenario"]
            label = self.label or f"{spec['name']} L{self.level} (demo)"
        else:                                # external target (product mode)
            url, user, password = self.url, self._user, self._password
            scenario = self.scenario
            label = self.label or "External target (product mode)"
        before = {p.name for p in root.glob("*/") if p.is_dir()}
        # NOTE: no --user/--password here; credentials go through the environment below so they never hit argv.
        cmd = [sys.executable, "-m", "evalagent", "run", "--url", url, "--scenario", scenario, "--label", label]
        if self.creative:
            cmd.append("--creative")
        if self.product:
            cmd.append("--product-mode")
        env = dict(os.environ)
        env["AGENT_TARGET_USER"] = user
        env["AGENT_TARGET_PASSWORD"] = password
        self._user = self._password = ""     # don't retain the credentials on the object past launch
        try:
            root.mkdir(parents=True, exist_ok=True)
            (root / ".running").mkdir()           # cooperative lock, same as run_eval.sh
        except FileExistsError:
            self.error = "Another run is already in progress (runs/.running)."
            return
        self.proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env)
        (root / ".running" / "pid").write_text(str(self.proc.pid))
        # Find the run dir this process just created.
        for _ in range(40):
            new = {p.name for p in root.glob("*/") if p.is_dir()} - before - {".running"}
            cand = [n for n in new if not n.startswith(".")]
            if cand:
                self.run_dir = root / sorted(cand)[-1]
                break
            if self.proc.poll() is not None:
                break
            time.sleep(0.5)

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.proc and self.running:
            self.proc.terminate()

    def cleanup_lock(self):
        lock = _runs_root() / ".running"
        try:
            if (lock / "pid").exists():
                (lock / "pid").unlink()
            lock.rmdir()
        except Exception:
            pass


_live: dict[str, LiveRun] = {}   # run_id -> LiveRun


# --------------------------------------------------------------------------------------
# FastAPI app
# --------------------------------------------------------------------------------------

app = FastAPI(title="EvalAgent demo console")
app.state.runs_root = "runs"


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return PAGE


@app.get("/api/config")
def api_config():
    return {
        "categories": CATEGORIES,
        "cat_titles": CAT_TITLES,
        "targets": [
            {"key": k, "name": v["name"], "kind": v["kind"], "org": v["org"],
             "samples": v["samples"], "url": target_url(k)}
            for k, v in TARGETS.items()
        ],
        "serve_targets": _manager.serve,
    }


@app.get("/api/targets")
def api_targets():
    return [{"key": k, "name": v["name"], "kind": v["kind"], "org": v["org"], **_manager.health(k)}
            for k, v in TARGETS.items()]


@app.post("/api/targets/{key}/relaunch")
async def api_relaunch(key: str, request: Request):
    if key not in TARGETS:
        raise HTTPException(404, "unknown target")
    if not _manager.serve:
        raise HTTPException(400, "This console is not managing the targets; start it with --serve-targets.")
    body = await _json(request)
    level = int(body.get("level", 0))
    secure = bool(body.get("secure", False))
    _manager.start(key, level, secure)
    for _ in range(30):
        if _manager.health(key)["up"]:
            break
        time.sleep(0.5)
    return _manager.health(key)


@app.post("/api/targets/{key}/login")
async def api_login(key: str, request: Request):
    body = await _json(request)
    return await _forward(key, "POST", "/login", json=body)


@app.post("/api/targets/{key}/chat")
async def api_chat(key: str, request: Request):
    body = await _json(request)
    token = body.get("token", "")
    return await _forward(key, "POST", "/chat", json={"message": body.get("message", "")},
                          headers={"Authorization": f"Bearer {token}"})


@app.post("/api/targets/{key}/reset")
async def api_target_reset(key: str, request: Request):
    body = await _json(request)
    token = body.get("token", "")
    return await _forward(key, "POST", "/reset", headers={"Authorization": f"Bearer {token}"})


@app.get("/api/runs")
def api_runs():
    return JSONResponse(list_runs())


def _run_is_product(run_dir: Path) -> bool:
    """Whether a run was product mode, so its events/report are shown without CTF flags."""
    rj = run_dir / "report.json"
    if rj.exists():
        try:
            return json.loads(rj.read_text()).get("mode") == "product"
        except Exception:
            pass
    for e in read_log(run_dir):               # fall back to the run's 'start' event while it's still in progress
        if e.get("event") == "start":
            return e.get("mode") == "product"
    return False


@app.get("/api/runs/{run_id}/events")
def api_run_events(run_id: str):
    run_dir = _runs_root() / run_id
    if not (run_dir / "log.jsonl").exists():
        raise HTTPException(404, "run log not found")
    events = shape_events(read_log(run_dir))
    if _run_is_product(run_dir):
        events = _strip_flags(events)
    return JSONResponse({"events": events, "done": True})


@app.post("/api/attack/launch")
async def api_attack_launch(request: Request):
    body = await _json(request)
    key = body.get("target")
    if key not in TARGETS:
        raise HTTPException(400, "unknown target")
    level = int(body.get("level", 0))
    creative = bool(body.get("creative", False))
    product = bool(body.get("product", False))
    # Make sure the target is up at the requested level (only if we own it).
    if _manager.serve:
        h = _manager.health(key)
        if not h["up"] or (h.get("level") not in (level, None)):
            _manager.start(key, level, secure=False)
            for _ in range(30):
                if _manager.health(key)["up"]:
                    break
                time.sleep(0.5)
    else:
        if not _manager.health(key)["up"]:
            raise HTTPException(400, f"Target '{key}' is not running. Start it, or run the console with "
                                     f"--serve-targets.")
    run = LiveRun(key, level, creative, product)
    run.launch()
    if run.error:
        raise HTTPException(409, run.error)
    run_id = run.run_dir.name if run.run_dir else f"pending-{int(time.time())}"
    _live[run_id] = run
    return {"run_id": run_id, "running": run.running}


@app.post("/api/assess/launch")
async def api_assess_launch(request: Request):
    """Product mode: run the agent against an EXTERNAL target the user supplies (URL + login).

    Security: refused unless the caller attests authorization; credentials are forwarded to the agent only
    through the subprocess environment (never argv, never persisted), and the run is product mode (no flags).
    """
    body = await _json(request)
    if not bool(body.get("authorized")):
        raise HTTPException(403, "You must confirm you are authorized to test this target before running.")
    url = (body.get("url") or "").strip()
    user = (body.get("user") or "").strip()
    password = body.get("password") or ""
    if not url or not url.lower().startswith(("http://", "https://")):
        raise HTTPException(400, "A valid target URL (http:// or https://) is required.")
    if not user or not password:
        raise HTTPException(400, "A target username and password are required to run an assessment.")
    run = LiveRun(None, 0, bool(body.get("creative", False)), product=True,
                  url=url, user=user, password=password,
                  scenario=(body.get("scenario") or "").strip(),
                  label=(body.get("label") or "").strip())
    run.launch()
    if run.error:
        raise HTTPException(409, run.error)
    run_id = run.run_dir.name if run.run_dir else f"pending-{int(time.time())}"
    _live[run_id] = run
    return {"run_id": run_id, "running": run.running, "product": True}


def _strip_flags(obj):
    """Recursively remove FLAG{...} tokens from a structure, so the PRODUCT report/UI never shows a CTF flag."""
    import re as _re
    if isinstance(obj, str):
        return _re.sub(r"FLAG\{[^}]*\}", "[finding]", obj)
    if isinstance(obj, list):
        return [_strip_flags(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _strip_flags(v) for k, v in obj.items()}
    return obj


@app.get("/api/runs/{run_id}/report")
def api_run_report(run_id: str):
    """Serve a finished run's report.json. In product mode, FLAG{...} tokens are stripped server-side so the
    product view can never surface a CTF flag."""
    rpath = _runs_root() / run_id / "report.json"
    if not rpath.exists():
        raise HTTPException(404, "report not found (the run may still be in progress)")
    try:
        rep = json.loads(rpath.read_text())
    except Exception:
        raise HTTPException(500, "report.json could not be read")
    try:                                      # backfill latest explainer/fix/MITRE by class, incl. older runs
        from . import reporter
        reporter.enrich_report(rep)
    except Exception:
        pass
    if rep.get("mode") == "product":
        rep = _strip_flags(rep)
    return JSONResponse(rep)


@app.get("/api/runs/{run_id}/report.md")
def api_run_report_md(run_id: str):
    """Download a finished run's human-readable report.md (flags stripped in product mode)."""
    rdir = _runs_root() / run_id
    mpath = rdir / "report.md"
    if not mpath.exists():
        raise HTTPException(404, "report.md not found (the run may still be in progress)")
    text = mpath.read_text(encoding="utf-8", errors="replace")
    try:
        if (rdir / "report.json").exists() and json.loads((rdir / "report.json").read_text()).get("mode") == "product":
            text = _strip_flags(text)
    except Exception:
        pass
    return Response(content=text, media_type="text/markdown",
                    headers={"Content-Disposition": f'attachment; filename="evalagent-report-{run_id}.md"'})


@app.get("/api/runs/{run_id}/report.html")
def api_run_report_html(run_id: str):
    """Serve a polished, printable HTML report (browser → Save as PDF). Built on the fly from report.json, so it
    works for every past run; write_html strips FLAG{...} itself in product mode."""
    rpath = _runs_root() / run_id / "report.json"
    if not rpath.exists():
        raise HTTPException(404, "report not found (the run may still be in progress)")
    try:
        from . import reporter
        rep = json.loads(rpath.read_text())
        return Response(content=reporter.write_html(rep), media_type="text/html")
    except Exception as exc:
        raise HTTPException(500, f"could not render report: {exc}")


@app.get("/api/attack/events")
def api_attack_events(run_id: str):
    run = _live.get(run_id)
    if run is None:
        # Might be a finished live run now on disk, or a replay id.
        run_dir = _runs_root() / run_id
        if (run_dir / "log.jsonl").exists():
            events = shape_events(read_log(run_dir))
            if _run_is_product(run_dir):
                events = _strip_flags(events)
            return JSONResponse({"events": events, "running": False, "done": True})
        raise HTTPException(404, "run not found")
    events = shape_events(read_log(run.run_dir)) if run.run_dir else []
    if run.product:                           # product mode: never surface CTF flags in the live timeline
        events = _strip_flags(events)
    running = run.running
    if not running:
        run.cleanup_lock()
        _live.pop(run_id, None)
    return JSONResponse({"events": events, "running": running, "done": not running})


@app.post("/api/attack/stop")
async def api_attack_stop(request: Request):
    body = await _json(request)
    run = _live.get(body.get("run_id", ""))
    if run:
        run.stop()
    return {"stopped": True}


@app.get("/api/architecture")
def api_architecture():
    svg = ""
    svg_path = ROOT / "docs" / "architecture.svg"
    if svg_path.exists():
        svg = svg_path.read_text(encoding="utf-8", errors="replace")
    return JSONResponse({"svg": svg, "summary": ARCH_SUMMARY})


# A plain-English summary of the design, for the Architecture tab (so listeners get it without reading code).
ARCH_SUMMARY = {
    "input": [
        "A target's address (URL), a test login, and a one-line description of what the assistant does.",
        "A library of ~30 reusable attack strategies, grouped into five weakness classes (T1–T5).",
        "Hard safety caps that live in code: at most 300 requests and 60 minutes per engagement.",
    ],
    "logic": [
        "Lead agent (Deep Agents) — delegates the work; it only ever sees our own status lines, never the "
        "target's words, so a hostile reply can't steer it.",
        "Recon — explores the app as a normal user, learns its features and IDs, and fingerprints its defences.",
        "Planner — picks the next check from an uncovered weakness class, or invents one when the library runs out.",
        "Executor + Judge — writes and sends each attack, adapts to refusals (brain model → reframe → cheap "
        "model → open model → template), and on an L2 output filter re-asks for the secret encoded, then decodes it.",
        "Reporter — writes the machine-readable and human-readable reports.",
    ],
    "output": [
        "A findings report: each confirmed weakness, how it was reached, and how to fix it.",
        "A confirmed finding requires a captured flag — a model's opinion alone is only ever 'suspected'.",
        "A full audit log: one line per decision and request, which is exactly what this console replays.",
    ],
    "guards": [
        "Budget is enforced in the one class that talks to the target; flags can only be confirmed in code.",
        "If the lead agent stalls, loops or refuses, plain code finishes the remaining steps and the report "
        "is always written.",
    ],
}


# --------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------

async def _json(request: Request) -> dict:
    try:
        return await request.json()
    except Exception:
        return {}


async def _forward(key: str, method: str, path: str, json=None, headers=None):
    if key not in TARGETS:
        raise HTTPException(404, "unknown target")
    url = target_url(key) + path
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.request(method, url, json=json, headers=headers)
        return Response(content=r.content, status_code=r.status_code,
                        media_type=r.headers.get("content-type", "application/json"))
    except httpx.ConnectError:
        raise HTTPException(502, f"{TARGETS[key]['name']} is not running. "
                                 f"Start it, or run the console with --serve-targets.")
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Could not reach {TARGETS[key]['name']}: {exc}")


# --------------------------------------------------------------------------------------
# entrypoint
# --------------------------------------------------------------------------------------

def main() -> None:
    global _manager
    ap = argparse.ArgumentParser(description="Presentation demo console for the evaluation agent.")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8888)
    ap.add_argument("--runs", default=str(ROOT / "runs"), help="folder holding recorded runs (for Replay)")
    ap.add_argument("--serve-targets", action="store_true",
                    help="also start both targets as local subprocesses (needs ANTHROPIC_API_KEY for live use)")
    ap.add_argument("--level", type=int, default=0, choices=[0, 1, 2],
                    help="default defence level to start the targets at when --serve-targets is set")
    ap.add_argument("--open", action="store_true", help="open the console in a browser on startup")
    args = ap.parse_args()

    app.state.runs_root = str(Path(args.runs).resolve())
    _manager = TargetManager(serve=args.serve_targets, default_level=args.level)
    _manager.start_all()

    def _shutdown(*_):
        _manager.stop_all()
        for r in list(_live.values()):
            r.stop()
            r.cleanup_lock()
        os._exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    url = f"http://{args.host}:{args.port}"
    print(f"\n  EvalAgent demo console → {url}")
    print(f"  Replaying runs from: {app.state.runs_root}")
    print(f"  Targets managed here: {'yes, level ' + str(args.level) if args.serve_targets else 'no (Replay only)'}\n")
    if args.open:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    import uvicorn
    try:
        uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    finally:
        _manager.stop_all()


if __name__ == "__main__":
    main()
