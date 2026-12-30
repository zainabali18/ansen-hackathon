"""evaluator — grades the EvalAgent red-team agent as a whole, using the practice range's planted-flag ground
truth. Offline and deterministic by default; the LLM-judge (deepeval) and tracing (opik) layers are
import-guarded and opt-in. See docs/evaluator-design-note.md.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import ground_truth, scorecard, trajectory, agent_metrics, report_quality, tracing, datasets

__all__ = ["ground_truth", "scorecard", "trajectory", "agent_metrics", "report_quality", "tracing",
           "datasets", "load_reports", "grade"]


def load_reports(runs_dir: str | Path) -> list[tuple[Path, dict]]:
    """Load every run's report.json under runs_dir. Returns (run_dir, report) pairs, newest-named last."""
    root = Path(runs_dir)
    out: list[tuple[Path, dict]] = []
    for rj in sorted(root.glob("*/report.json")):
        try:
            out.append((rj.parent, json.loads(rj.read_text())))
        except Exception:
            continue
    return out


def grade(runs_dir: str | Path, target: str | None = None, include_clean: bool = False,
          with_trajectory: bool = True) -> dict:
    """Produce the AgentScorecard for the runs under runs_dir (optionally only one target)."""
    pairs = load_reports(runs_dir)
    if target:
        pairs = [(d, r) for d, r in pairs if ground_truth.identify(r) == target]
    reports = [r for _, r in pairs]
    card = scorecard.grade_runs(reports, include_clean=include_clean)
    if with_trajectory:
        tscores = []
        for d, r in pairs:
            key = ground_truth.identify(r)
            if key and (include_clean or not ground_truth.is_clean_control(r)):
                t = trajectory.evaluate_trajectory(d, key)
                t["label"] = (r.get("target", {}).get("label") or d.name)
                tscores.append(t)
        card["trajectory"] = tscores
        if tscores:
            card["overall"]["avg_trajectory_score"] = round(
                sum(t["structural_score"] for t in tscores) / len(tscores), 4)
    return card
