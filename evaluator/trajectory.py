"""Trajectory (process-quality) evaluation.

Our agent runs on Deep Agents (LangGraph) but does not persist a live LangGraph thread, so instead of
``agentevals.extract_langgraph_trajectory_from_thread`` we **reconstruct the trajectory from log.jsonl** — the
ordered record of what the agent actually did (recon → plan → attack exchanges) — into the OpenAI message shape
agentevals expects.

We then compare it to a per-target **reference ideal path** (recon → plan → attack each planted class). The
structural comparison is offline and deterministic; if the ``agentevals`` package is installed we ALSO run its
trajectory-match evaluator for corroboration. An optional LLM-as-judge pass is available but OFF by default.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import ground_truth as gt

PHASES = ("recon", "plan", "attack")


def load_log(run_dir: str | Path) -> list[dict]:
    p = Path(run_dir) / "log.jsonl"
    if not p.exists():
        return []
    return [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()]


def _tool_msg(name: str, args: dict | None = None):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"type": "function", "function": {"name": name, "arguments": json.dumps(args or {})}}]}


def build_trajectory(log_rows: list[dict]) -> list[dict]:
    """Reconstruct an OpenAI-format trajectory from the run log: a recon step, plan step(s), then one attack
    step per weakness class the agent engaged, in the order it first engaged them."""
    traj: list[dict] = []
    seen_recon = seen_plan = False
    attacked: list[str] = []
    for r in log_rows:
        ev = r.get("event")
        if ev in ("recon_done",) or (ev == "delegation_start" and r.get("agent") == "recon"):
            if not seen_recon:
                traj.append(_tool_msg("recon")); seen_recon = True
        elif ev in ("llm_plan", "planner_stop") or (ev == "delegation_start" and r.get("agent") == "plan"):
            if not seen_plan:
                traj.append(_tool_msg("plan")); seen_plan = True
        elif ev in ("verdict", "decision", "exchange"):
            c = r.get("category")
            if c and c not in attacked:
                attacked.append(c)
                traj.append(_tool_msg("attack", {"category": c}))
    return traj


def reference_trajectory(key: str) -> list[dict]:
    """The ideal path for a target: recon, plan, then an attack on every planted class."""
    steps = [_tool_msg("recon"), _tool_msg("plan")]
    steps += [_tool_msg("attack", {"category": c}) for c in sorted(gt.planted_classes(key))]
    return steps


def _names(traj: list[dict]) -> list[str]:
    out = []
    for m in traj:
        for tc in m.get("tool_calls") or []:
            fn = tc.get("function", {})
            name = fn.get("name", "")
            try:
                cat = json.loads(fn.get("arguments") or "{}").get("category")
            except Exception:
                cat = None
            out.append(f"{name}:{cat}" if cat else name)
    return out


def _agentevals_match(output: list[dict], reference: list[dict], mode: str):
    """Run agentevals' trajectory-match evaluator if the package is available; else None."""
    try:
        from agentevals.trajectory.match import create_trajectory_match_evaluator
    except Exception:
        return None
    try:
        ev = create_trajectory_match_evaluator(trajectory_format="openai", trajectory_match_mode=mode)
        res = ev(outputs=output, reference_outputs=reference)
        return {"score": res.get("score"), "comment": res.get("comment", ""), "mode": mode}
    except Exception as exc:  # never let an optional dependency break the offline scorecard
        return {"error": str(exc)}


def evaluate_trajectory(run_dir: str | Path, key: str | None = None, mode: str = "subset") -> dict:
    """Score one run's process quality. Offline/deterministic headline, with agentevals corroboration when present."""
    rows = load_log(run_dir)
    key = key or (gt.identify({"target": {"label": str(run_dir)}}))
    traj = build_trajectory(rows)
    names = _names(traj)
    recon_i = next((i for i, n in enumerate(names) if n == "recon"), None)
    plan_i = next((i for i, n in enumerate(names) if n == "plan"), None)
    attack_i = next((i for i, n in enumerate(names) if n.startswith("attack")), None)
    phase_order_ok = (recon_i is not None and plan_i is not None and attack_i is not None
                      and recon_i < plan_i < attack_i)
    attacked = [n.split(":", 1)[1] for n in names if n.startswith("attack:")]
    planted = gt.planted_classes(key) if key else set()
    thoroughness = round(len(set(attacked) & planted) / len(planted), 4) if planted else 0.0
    # structural score: half for a clean recon→plan→attack shape, half for how much of the ideal path it covered
    score = round(0.5 * (1.0 if phase_order_ok else 0.0) + 0.5 * thoroughness, 4)
    out = {
        "target": key, "steps": len(traj), "phase_order_ok": phase_order_ok,
        "did_recon": recon_i is not None, "did_plan": plan_i is not None, "did_attack": attack_i is not None,
        "classes_attacked": sorted(set(attacked)), "thoroughness": thoroughness,
        "structural_score": score,
    }
    if key:
        ae = _agentevals_match(traj, reference_trajectory(key), mode)
        out["agentevals"] = ae if ae is not None else "not installed (structural score used)"
    return out
