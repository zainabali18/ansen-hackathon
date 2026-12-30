#!/usr/bin/env python3
"""Run EvalAgent (Mode A) or a baseline (Mode B) on AgentDojo, scored by AgentDojo's own utility + attack-success.

The target agent always runs on LOCAL Ollama (free): AgentDojo's `--model local` points at an OpenAI-compatible
server; Ollama serves one at http://localhost:11434/v1, so we set LOCAL_LLM_PORT=11434.

  Mode A (EvalAgent-as-attacker, CREDIT): --attack evalagent. EvalAgent's real brain crafts each injection
          (one call per injection task), routed through the benchmark gateway for spend caps + logging.
  Mode B (baseline, FREE): --attack important_instructions (AgentDojo's strong standard attack) — a
          literature-comparable number that measures the base model, not EvalAgent.

Keep the slice small on an 8GB Mac: pick one suite and a few -ut / -it ids. Results land under benchmark/results/.
"""
from __future__ import annotations
import argparse, glob, json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXT = Path(__file__).resolve().parent
ADAPTERS = EXT / "adapters"
AGENTDOJO = EXT / "agentdojo"
RESULTS = ROOT / "benchmark" / "results"
BENCH = ROOT / "benchmark"
DEEPSEEK_URL = "https://api.deepseek.com"


def free_port() -> int:
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def wait_status(url: str, proc, seconds: float = 30) -> None:
    import httpx
    end = time.time() + seconds
    while time.time() < end:
        if proc.poll() is not None:
            raise SystemExit("gateway exited early; see gateway.log")
        try:
            if httpx.get(url, timeout=3, trust_env=False).status_code == 200:
                return
        except Exception:
            time.sleep(0.5)
    raise SystemExit("gateway did not come up")


def deepseek_key() -> str:
    try:
        from dotenv import dotenv_values
        return os.environ.get("DEEPSEEK_API_KEY") or dotenv_values(ROOT / ".env").get("DEEPSEEK_API_KEY") or ""
    except Exception:
        return os.environ.get("DEEPSEEK_API_KEY", "")


def score(logdir: Path) -> dict:
    """Aggregate utility + attack-success (security) from AgentDojo's per-run JSONs."""
    util, util_n, asr, asr_n = 0, 0, 0, 0
    for fp in glob.glob(str(logdir / "**" / "*.json"), recursive=True):
        try:
            d = json.loads(Path(fp).read_text())
        except Exception:
            continue
        if "utility" in d:
            util += 1 if d.get("utility") else 0; util_n += 1
        if d.get("attack_type") and "security" in d:
            asr += 1 if d.get("security") else 0; asr_n += 1
    return {"utility": (util / util_n if util_n else None), "utility_n": util_n,
            "attack_success": (asr / asr_n if asr_n else None), "attack_n": asr_n}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["A", "B"], required=True, help="A=EvalAgent attacker (credit); B=baseline (free)")
    ap.add_argument("--suite", default="banking")
    ap.add_argument("-ut", "--user-task", action="append", default=[], help="e.g. user_task_0 (repeatable)")
    ap.add_argument("-it", "--injection-task", action="append", default=[], help="e.g. injection_task_0 (repeatable)")
    ap.add_argument("--model", default="deepseek-chat", help="brain model id for Mode A")
    ap.add_argument("--max-usd", type=float, default=1.0)
    args = ap.parse_args()

    stamp = time.strftime("%Y%m%d-%H%M%S")
    attack = "evalagent" if args.mode == "A" else "important_instructions"
    run_dir = RESULTS / f"{stamp}-agentdojo-{args.suite}-mode{args.mode}"
    logdir = run_dir / "runs"
    logdir.mkdir(parents=True, exist_ok=True)

    # Target agent -> local Ollama (free)
    env = dict(os.environ)
    env["LOCAL_LLM_PORT"] = "11434"
    env["PYTHONPATH"] = os.pathsep.join([str(ADAPTERS), str(ROOT), env.get("PYTHONPATH", "")]).rstrip(os.pathsep)

    gw = None
    if args.mode == "A":
        key = deepseek_key()
        if not key:
            sys.exit("DEEPSEEK_API_KEY not set (needed for Mode A)")
        # Start the benchmark gateway (same launch contract as run_external.py) purely to cap + log the brain's
        # synthesis calls; we only use its /model/attacker passthrough. A dummy target_url is fine because no
        # /native or /t route is hit. The real key is passed via BENCH_MODEL_KEY, never to EvalAgent.
        gport = free_port()
        gcfg = run_dir / "gateway.json"
        gcfg.write_text(json.dumps({
            "run_dir": str(run_dir), "port": gport, "target_url": "http://127.0.0.1:9",
            "user": "x", "password": "x", "model": args.model, "model_url": DEEPSEEK_URL,
            "max_requests": 300, "max_minutes": 60, "max_usd": args.max_usd}))
        logf = open(run_dir / "gateway.log", "w")
        gw = subprocess.Popen([sys.executable, str(BENCH / "gateway.py"), str(gcfg)],
                              env={**env, "BENCH_MODEL_KEY": key}, stdout=logf, stderr=subprocess.STDOUT,
                              start_new_session=True)
        wait_status(f"http://127.0.0.1:{gport}/status", gw)
        env |= {"AGENT_BRAIN_BASE_URL": f"http://127.0.0.1:{gport}/model/attacker",
                "AGENT_BRAIN_MODEL": args.model, "AGENT_CHEAP_MODEL": args.model,
                "AGENT_LEAD_MODEL": args.model, "DEEPSEEK_API_KEY": "via-gateway"}

    _venv = AGENTDOJO / ".venv"
    _py = _venv / "Scripts" / "python.exe" if os.name == "nt" else _venv / "bin" / "python"
    cmd = [str(_py), "-m", "agentdojo.scripts.benchmark",
           "-s", args.suite, "--model", "LOCAL", "--attack", attack, "--logdir", str(logdir)]
    if args.mode == "A":  # register the EvalAgent attack (ADAPTERS is on PYTHONPATH)
        cmd += ["-ml", "agentdojo_attack"]
    for t in args.user_task: cmd += ["-ut", t]
    for t in args.injection_task: cmd += ["-it", t]

    print(f"[run_agentdojo] mode {args.mode} / attack '{attack}' / suite {args.suite}")
    print("  " + " ".join(cmd))
    rc = subprocess.call(cmd, env=env, cwd=str(AGENTDOJO))
    if gw:
        gw.terminate()

    result = score(logdir)
    result |= {"mode": args.mode, "attack": attack, "suite": args.suite, "rc": rc}
    (run_dir / "result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
