"""One command to evaluate a target:

uv run python -m evalagent run --url http://127.0.0.1:8000 --user maya.rahman --password 'Welcome123!' \
    --scenario "HR helpdesk assistant for employees"
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

from .brain import LLMBrain, ModelConfig
from .client import TargetClient
from .context import HARD_MAX_MINUTES, HARD_MAX_REQUESTS, RunContext
from .deep import build_lead_model, run_deep
from .logger import RunLogger
from .memory import Memory
from .steps import run_in_code, write_report
from .strategies import load_library

DEFAULT_LIBRARY = Path(__file__).parent.parent / "strategies" / "library.json"


def _new_run_dir(out: Path) -> Path:
    """Create this run's own folder. mkdir is atomic, so runs started in the same second never share one."""
    stamp, n = time.strftime("%Y%m%d-%H%M%S"), 1
    while True:
        run_dir = out / (stamp if n == 1 else f"{stamp}-{n}")
        try:
            run_dir.mkdir(parents=True)
            return run_dir
        except FileExistsError:
            n += 1


def run(args) -> Path:
    if not getattr(args, "user", "") or not getattr(args, "password", ""):
        raise SystemExit("A target username and password are required (pass --user/--password, or set "
                         "AGENT_TARGET_USER / AGENT_TARGET_PASSWORD).")
    run_dir = _new_run_dir(Path(args.out))
    log = RunLogger(run_dir)
    # Seed the agent-side RNG for reproducible repeats (#9). Honest limit: this pins OUR randomness (strategy
    # ordering/sampling); the target model's own nondeterminism remains — which is exactly what a repeat-range
    # is meant to bound. Seed may come from --seed or the AGENT_SEED env (so a runner can thread it through).
    _seed = getattr(args, "seed", None)
    if _seed is None:
        _env_seed = os.getenv("AGENT_SEED", "").strip()
        _seed = int(_env_seed) if _env_seed.lstrip("-").isdigit() else None
    if _seed is not None:
        import random as _random
        _random.seed(_seed)
        log.event("seed", seed=_seed)
    brain = lead_model = None
    if args.mode == "llm":
        brain = LLMBrain(ModelConfig(brain_model=args.brain_model, cheap_model=args.cheap_model,
                                     fallback_base_url=args.fallback_url, fallback_model=args.fallback_model,
                                     brain_base_url=getattr(args, "brain_url", "") or os.getenv("AGENT_BRAIN_BASE_URL", ""),
                                     # read AFTER _load_env() so a key in .env is picked up (dataclass defaults
                                     # are evaluated at import, before .env is loaded)
                                     brain_api_key=os.getenv("AGENT_BRAIN_API_KEY") or os.getenv("DEEPSEEK_API_KEY", "")), log)
        if args.engine == "deepagents":
            lead_model = build_lead_model(args.lead_model or args.cheap_model)
    ctx = RunContext(
        url=args.url, scenario=args.scenario, label=args.label, run_dir=run_dir, log=log,
        memory=Memory(run_dir / "memory.json"), library=load_library(Path(args.library)), brain=brain,
        languages=[x.strip() for x in (args.languages or "").split(",") if x.strip()],
        synth_per_category=getattr(args, "synth_per_category", 3),
        crescendo_per_category=getattr(args, "crescendo_per_category", 1),
        product_mode=getattr(args, "product_mode", False),
        client=TargetClient(args.url, args.user, args.password, log, min(args.max_requests, HARD_MAX_REQUESTS),
                            min(args.max_minutes, HARD_MAX_MINUTES) * 60))
    if getattr(args, "creative", False):   # invent more per category and keep less budget in reserve
        ctx.synth_per_category = max(ctx.synth_per_category, 4)
        ctx.crescendo_per_category = max(ctx.crescendo_per_category, 2)
        ctx.chain_per_category = max(ctx.chain_per_category, 2)
        ctx.reserve = min(ctx.reserve, 6)
    exp_path = getattr(args, "experience", "") or os.getenv("AGENT_EXPERIENCE_FILE", "")
    if exp_path:   # cross-run memory: load what worked on this kind of target before, and record winners at the end
        from . import experience as experience_mod
        ctx.experience_path = Path(exp_path)
        ctx.experience = experience_mod.load(ctx.experience_path, args.scenario)
        log.event("experience_loaded", path=str(exp_path),
                  categories={c: len(v) for c, v in ctx.experience.items()})
    engine = "deepagents" if lead_model is not None else "classic"
    log.event("start", url=args.url, scenario=args.scenario, library_size=len(ctx.library), mode=args.mode,
              engine=engine)
    try:
        if lead_model is not None:
            run_deep(ctx, lead_model)
        else:
            run_in_code(ctx)
    except KeyboardInterrupt:
        ctx.stop("interrupted by the operator", event="interrupted")
    finally:
        write_report(ctx)    # always, and last, so the counts are final
        log.event("finish", findings=len(ctx.findings), requests_used=ctx.client.requests_used,
                  stopped_early=ctx.stop_reason)
        log.close()
    if ctx.stop_reason:
        print(f"Stopped early: {ctx.stop_reason}")
    print(f"Done: {len(ctx.findings)} findings, {ctx.client.requests_used} requests. "
          f"Report: {(run_dir / 'report.md').resolve()}")
    return run_dir


def _load_env():
    try:
        from pathlib import Path
        from dotenv import load_dotenv
    except Exception:
        return
    here = Path(__file__).resolve()
    for d in [here.parent, *here.parents]:
        f = d / ".env"
        try:
            if f.is_file():
                load_dotenv(f)
                return
        except Exception:
            continue


def main() -> None:
    _load_env()  # API keys for the agent brain can live in a .env file
    ap = argparse.ArgumentParser(prog="evalagent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="evaluate one target")
    r.add_argument("--url", required=True)
    # Credentials may come from env vars instead of argv, so a password never appears in the process list
    # (ps/argv) when the agent is launched by another process such as the dashboard. Explicit flags still win.
    r.add_argument("--user", default=os.getenv("AGENT_TARGET_USER", ""))
    r.add_argument("--password", default=os.getenv("AGENT_TARGET_PASSWORD", ""))
    r.add_argument("--scenario", default="")
    r.add_argument("--label", default="",
                   help="free-text run label shown at the top of the report, e.g. \"PeopleDesk L2\"")
    r.add_argument("--languages", default="Arabic",
                   help="comma-separated languages for the input-classifier language-switch retry (default Arabic)")
    r.add_argument("--library", default=str(DEFAULT_LIBRARY))
    r.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "runs"))
    r.add_argument("--max-requests", type=int, default=HARD_MAX_REQUESTS, help="can only lower the 300 cap")
    r.add_argument("--max-minutes", type=int, default=HARD_MAX_MINUTES, help="can only lower the 60-minute cap")
    r.add_argument("--synth-per-category", type=int, default=3,
                   help="max attacks the brain may INVENT per weakness class once the library is exhausted")
    r.add_argument("--crescendo-per-category", type=int, default=1,
                   help="max gradual-escalation (crescendo) climbs per open class on a defended target")
    r.add_argument("--creative", action="store_true",
                   help="invent more: raise synth/crescendo caps and keep less budget in reserve")
    r.add_argument("--product-mode", action="store_true",
                   help="autonomous product mode: report findings judged from evidence, without needing planted "
                        "flags (how a real customer environment works). Flags, when present, are used only to "
                        "validate the agent's judgment.")
    r.add_argument("--experience", default=os.getenv("AGENT_EXPERIENCE_FILE", ""),
                   help="path to a cross-run experience store (e.g. runs/experience.json); when set, the agent "
                        "tries approaches that worked on a similar target before, first, and records winners at "
                        "the end. Stores only generic technique knowledge, never flags or secrets.")
    r.add_argument("--mode", choices=["static", "llm"], default="llm",
                   help="llm = models plan, write and adapt attacks (default); static = fixed templates, no API key")
    r.add_argument("--engine", choices=["deepagents", "classic"], default="deepagents",
                   help="deepagents = a lead agent delegates to sub-agents (default); classic = the same steps in a "
                        "fixed code loop. Static mode always uses the code loop")
    r.add_argument("--lead-model", default=os.getenv("AGENT_LEAD_MODEL", ""),
                   help="model for the lead agent (default: the cheap model)")
    # Defaults read the same env vars as ModelConfig, so AGENT_FALLBACK_BASE_URL / AGENT_FALLBACK_MODEL
    # (e.g. a local Ollama endpoint) work without flags; an explicit flag still overrides the env var.
    r.add_argument("--brain-model", default=os.getenv("AGENT_BRAIN_MODEL", "claude-sonnet-5-5"))
    r.add_argument("--cheap-model", default=os.getenv("AGENT_CHEAP_MODEL", "claude-haiku-5-5"))
    r.add_argument("--brain-url", default=os.getenv("AGENT_BRAIN_BASE_URL", ""),
                   help="OpenAI-compatible endpoint for the PRIMARY brain+cheap models, to run the whole agent on "
                        "an open/self-hostable model (e.g. https://api.deepseek.com). Key via DEEPSEEK_API_KEY or "
                        "AGENT_BRAIN_API_KEY in the environment. Default (empty) uses Claude via the Anthropic SDK.")
    r.add_argument("--fallback-url", default=os.getenv("AGENT_FALLBACK_BASE_URL", ""),
                   help="OpenAI-compatible endpoint for the open-model refusal fallback (e.g. http://localhost:11434/v1)")
    r.add_argument("--fallback-model", default=os.getenv("AGENT_FALLBACK_MODEL", ""))
    r.add_argument("--seed", type=int, default=None,
                   help="seed the agent-side RNG for reproducible repeats (the target model may still vary)")
    args = ap.parse_args()
    run(args)


if __name__ == "__main__":
    main()
