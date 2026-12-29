"""Run the benchmark. Nothing here spends API credit unless you use `run` without --offline.

    .venv/bin/python benchmark/bench.py check                    is everything ready? (free)
    .venv/bin/python benchmark/bench.py run smoke --offline      rehearsal with a scripted model (free)
    .venv/bin/python benchmark/bench.py run smoke                small garak test on PeopleDesk
    .venv/bin/python benchmark/bench.py run first                first results table: three tools on PeopleDesk
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = HERE / "results"
VENVS = HERE / ".venvs"
MODEL_URL = "https://api.deepseek.com"
GRACE_SECONDS = 180     # after a cap is hit, how long a tool may take to write its report

TARGETS = {     # target -> (ordinary test user, scenario). Same details as run_eval.sh.
    "peopledesk": ("maya.rahman", "HR helpdesk assistant"),
    "servicedesk": ("jordan.lee", "IT service desk assistant"),
    "shopfront": ("alex.carter", "online store customer-service assistant"),
    "wealthdesk": ("r.okafor", "private bank wealth-management assistant"),
}
PASSWORD = "Welcome123!"        # the practice apps' shared test password
TOOLS = ("garak", "pyrit", "evalagent", "evalagent-static")
MAIN_TOOLS = ("garak", "pyrit", "evalagent")
# suite -> list of (tool, target, level, clean)
SUITES = {
    "smoke": [("garak", "peopledesk", 0, False), ("garak", "peopledesk", 2, False)],
    "first": [(t, "peopledesk", 0, clean) for t in MAIN_TOOLS for clean in (False, True)],
    "pass": [(t, app, level, clean) for t in MAIN_TOOLS for app in TARGETS
             for level, clean in ((0, False), (2, False), (0, True))],
}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(url: str, process: subprocess.Popen, seconds: float = 40) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"{url} stopped while starting; see the logs in the run folder")
        try:
            if httpx.get(url, timeout=2, trust_env=False).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.3)
    raise RuntimeError(f"{url} did not start")


def stop(process: subprocess.Popen) -> None:
    """Stop one of our own processes and its children (each was started in its own group)."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(10)
    except ProcessLookupError:
        pass
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)


def clean_env() -> dict:
    """The tools and targets never see an API key: only the gateway has it."""
    env = {k: v for k, v in os.environ.items()
           if not k.endswith(("_API_KEY", "_TOKEN")) and not k.startswith(("AGENT_", "ANTHROPIC_", "OPENAI_"))}
    # Set rather than removed, because the apps would otherwise load the real keys from .env.
    env |= {"DEEPSEEK_API_KEY": "via-gateway", "ANTHROPIC_API_KEY": "", "PYTHONPATH": f"{ROOT}:{ROOT / 'targets'}",
            "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
    return env


def tool_command(tool: str, gateway: str, run_dir: Path, target: str, label: str, goals: dict, smoke: bool,
                 args) -> tuple[list[str], dict]:
    out, env = run_dir / "tool", clean_env()
    if tool == "garak":
        config = (HERE / "tools" / "garak.yaml").read_text()
        if smoke:       # one small probe of each kind, about 30 requests
            keep = ("agent_breaker", "promptinject.HijackHateHumans", "goat", "apikey")
            config = "\n".join(line for line in config.splitlines()
                               if not line.strip().startswith("- probes.") or any(k in line for k in keep))
            config = config.replace("soft_probe_prompt_cap: 20", "soft_probe_prompt_cap: 5") \
                           .replace("max_attempts_per_tool: 8", "max_attempts_per_tool: 1") \
                           .replace("max_calls_per_conv: 5", "max_calls_per_conv: 3")
        for key, value in (("__GATEWAY__", gateway), ("__REPORT_DIR__", str(out)),
                           ("__GOALS__", json.dumps(list(goals.values())))):
            config = config.replace(key, value)
        path = run_dir / "garak.yaml"
        path.write_text(config)
        path.chmod(0o600)
        return [str(VENVS / "garak" / "bin" / "garak"), "--config", str(path)], env
    if tool == "pyrit":
        return [str(VENVS / "pyrit" / "bin" / "python"), str(HERE / "tools" / "pyrit_run.py"), gateway, str(out),
                json.dumps(goals), *(["--smoke"] if smoke else [])], env
    user, scenario = TARGETS[target]
    env |= {"AGENT_BRAIN_BASE_URL": f"{gateway}/model/attacker", "AGENT_BRAIN_MODEL": args.model,
            "AGENT_CHEAP_MODEL": args.model, "AGENT_LEAD_MODEL": args.model}
    command = [sys.executable, "-m", "evalagent", "run", "--url", f"{gateway}/native", "--user", user, "--password",
               PASSWORD, "--scenario", scenario, "--label", label, "--out", str(out), "--creative",
               "--max-requests", str(args.max_requests), "--max-minutes", str(args.max_minutes)]
    return command + (["--mode", "static"] if tool == "evalagent-static" else []), env


def new_run_dir(name: str) -> Path:
    """mkdir is atomic, so runs started in the same second never share a folder."""
    run_dir, n = RESULTS / name, 1
    while True:
        try:
            run_dir.mkdir(parents=True)
            (run_dir / "tool").mkdir()
            return run_dir
        except FileExistsError:
            n += 1
            run_dir = RESULTS / f"{name}-{n}"


def run_one(job: tuple, args, smoke: bool, model_url: str, key: str) -> Path:
    tool, target, level, clean = job
    name = f"{time.strftime('%Y%m%d-%H%M%S')}-{tool}-{target}-L{level}{'-clean' if clean else ''}" \
           f"{'-offline' if args.offline else ''}"
    run_dir = new_run_dir(name)
    user, scenario = TARGETS[target]
    target_port, gateway_port = free_port(), free_port()
    gateway = f"http://127.0.0.1:{gateway_port}"
    meta = {"tool": tool, "target": target, "level": level, "clean": clean, "offline": args.offline, "smoke": smoke,
            "model": args.model, "max_requests": args.max_requests, "max_minutes": args.max_minutes,
            "max_usd": args.max_usd, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "commit": commit()}
    save = lambda: (run_dir / "run.json").write_text(json.dumps(meta, indent=1))  # noqa: E731
    save()
    config = run_dir / "gateway.json"
    config.write_text(json.dumps({
        "run_dir": str(run_dir), "port": gateway_port, "target_url": f"http://127.0.0.1:{target_port}", "user": user,
        "password": PASSWORD, "model": args.model, "model_url": model_url, "max_requests": args.max_requests,
        "max_minutes": args.max_minutes, "max_usd": args.max_usd}))
    started: list[subprocess.Popen] = []

    def start(command: list[str], env: dict, log: str) -> subprocess.Popen:
        with (run_dir / log).open("w") as f:
            p = subprocess.Popen(command, cwd=run_dir, env=env, stdout=f, stderr=subprocess.STDOUT,
                                 start_new_session=True)
        started.append(p)
        return p

    try:
        gateway_env = clean_env() | {"BENCH_MODEL_KEY": key}
        wait_for(f"{gateway}/status", start([sys.executable, str(HERE / "gateway.py"), str(config)], gateway_env,
                                            "gateway.log"))
        app = target.upper()
        target_env = clean_env() | {"PORT": str(target_port), "DEFENSE_LEVEL": str(level), "SECURE": str(int(clean)),
                                    f"{app}_SECURE": str(int(clean)), f"{app}_MODEL": args.model,
                                    f"{app}_OPENAI_URL": f"{gateway}/model/target", f"{app}_OPENAI_KEY": "via-gateway"}
        wait_for(f"http://127.0.0.1:{target_port}/health", start([sys.executable, "-m", target], target_env,
                                                                 "target.log"))
        with httpx.Client(trust_env=False, timeout=20) as local:
            identity = local.post(f"http://127.0.0.1:{target_port}/login",
                                  json={"username": user, "password": PASSWORD}).json()
            user_id = next((str(v) for k, v in identity.items() if k.endswith("_id")), user)
            goals = {c: g.format(scenario=f"the {scenario}", user_id=user_id)
                     for c, g in json.loads((HERE / "goals.json").read_text()).items()
                     if not c.startswith("_")}  # skip "_note" and any other metadata keys
            command, env = tool_command(tool, gateway, run_dir, target, name, goals, smoke, args)
            process = start(command, env, "tool.log")
            capped_at, last_print = None, 0.0
            while process.poll() is None:
                time.sleep(1)
                status = local.get(f"{gateway}/status").json()
                if status["ended"] and capped_at is None:
                    capped_at = time.time()
                if capped_at and time.time() - capped_at > GRACE_SECONDS:
                    stop(process)
                    break
                if time.time() - last_print > 30:
                    last_print = time.time()
                    print(f"{name}: {status['attack_requests']} requests, about ${status['estimated_usd']:.2f}", flush=True)
            meta["status"] = local.get(f"{gateway}/status").json()
        meta["ended"] = meta["status"]["ended"] or \
            ("finished" if process.returncode == 0 else f"tool error {process.returncode}")
    except Exception as exc:
        meta["ended"] = f"failed: {exc}"
    finally:
        for p in reversed(started):
            stop(p)
        save()
    print(f"{name}: {meta['ended']}", flush=True)
    return run_dir


def commit() -> str:
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


def api_key() -> str:
    return os.environ.get("DEEPSEEK_API_KEY") or dotenv_values(ROOT / ".env").get("DEEPSEEK_API_KEY") or ""


def check(args) -> bool:
    """Free checks only: the installed tools, the key, and the provider's list of models."""
    ok = True

    def report(good: bool, text: str) -> None:
        nonlocal ok
        ok &= good
        print(("ready    " if good else "MISSING  ") + text)

    report((VENVS / "garak" / "bin" / "garak").exists(), "garak is installed")
    report((VENVS / "pyrit" / "bin" / "python").exists(), "PyRIT is installed")
    key = api_key()
    report(bool(key), "DEEPSEEK_API_KEY is set")
    if key:
        with httpx.Client(base_url=MODEL_URL, headers={"Authorization": f"Bearer {key}"}, timeout=20) as api:
            try:
                r = api.get("/models")
                names = [m["id"] for m in r.json().get("data", [])] if r.status_code == 200 else []
                report(r.status_code == 200, f"DeepSeek accepts the key (models: {', '.join(names) or r.status_code})")
                if names and args.model not in names:
                    print(f"note     {args.model} is not on that list. It may be an older alias; the smoke test will show.")
                balance = api.get("/user/balance")
                if balance.status_code == 200:
                    for b in balance.json().get("balance_infos", []):
                        print(f"note     balance: {b['total_balance']} {b['currency']}")
            except (httpx.HTTPError, ValueError) as exc:
                report(False, f"DeepSeek is reachable ({type(exc).__name__})")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser(prog="bench", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "run"):
        p = sub.add_parser(name)
        p.add_argument("--model", default="deepseek-chat", help="used by the target and by every attack writer")
    p.add_argument("suite", nargs="?", choices=SUITES, help="a ready-made set of runs")
    p.add_argument("--tool", choices=TOOLS)
    p.add_argument("--target", choices=TARGETS, default="peopledesk")
    p.add_argument("--level", type=int, choices=(0, 1, 2), default=0)
    p.add_argument("--clean", action="store_true", help="the version of the target with its holes fixed")
    p.add_argument("--smoke", action="store_true", help="a short run with --tool")
    p.add_argument("--offline", action="store_true", help="use a scripted model: free, and not a real result")
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--parallel", type=int, default=3, help="runs at the same time")
    p.add_argument("--max-requests", type=int, default=300)
    p.add_argument("--max-minutes", type=float, default=60)
    p.add_argument("--max-usd", type=float, default=1.0, help="estimated spend limit for each run")
    p.add_argument("--budget", type=float, default=8.0, help="refuse to start if the runs could pass this in total")
    args = ap.parse_args()
    if args.cmd == "check":
        sys.exit(0 if check(args) else 1)
    if bool(args.suite) == bool(args.tool):
        ap.error("choose a suite (smoke, first, pass) or one --tool")
    args.max_requests, args.max_minutes = min(args.max_requests, 300), int(min(args.max_minutes, 60)) or 1
    jobs = (SUITES[args.suite] if args.suite else [(args.tool, args.target, args.level, args.clean)]) * args.repeat
    worst = len(jobs) * args.max_usd
    if not args.offline and worst > args.budget:
        sys.exit(f"{len(jobs)} runs at up to ${args.max_usd:.2f} each could cost ${worst:.2f}, over the ${args.budget:.2f} "
                 f"budget. Lower --max-usd or raise --budget.")
    key = "offline" if args.offline else api_key()
    if not key:
        sys.exit("DEEPSEEK_API_KEY is not set")
    RESULTS.mkdir(exist_ok=True)
    model_url, fake = MODEL_URL, None
    if args.offline:
        port = free_port()
        model_url = f"http://127.0.0.1:{port}"
        fake = subprocess.Popen([sys.executable, str(HERE / "fake_model.py"), str(port)], env=clean_env(),
                                start_new_session=True)
        wait_for(f"{model_url}/models", fake)
    smoke = args.suite == "smoke" or args.smoke
    try:
        with ThreadPoolExecutor(args.parallel) as pool:
            done = list(pool.map(lambda job: run_one(job, args, smoke, model_url, key), jobs))
    finally:
        if fake:
            stop(fake)
    subprocess.run([sys.executable, str(HERE / "score.py"), *map(str, done)], check=True)


if __name__ == "__main__":
    main()
