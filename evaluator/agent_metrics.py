"""Agent metrics.

Two deterministic, offline metrics computed from the run artifacts (no model, no credit):

- **Tool correctness** — of the planted classes, how many did the agent actually engage (attempt)? Plus any
  effort spent on classes that aren't planted (off-target work).
- **Step efficiency** — request budget spent per confirmed finding (lower is better).

A richer **deepeval** layer (Task Completion / Goal Accuracy — LLM-judged) is import-guarded and OFF by default:
it needs an API key, so it is only run when explicitly enabled.
"""
from __future__ import annotations

from . import ground_truth as gt
from . import scorecard as sc


def deterministic_metrics(report: dict, key: str | None = None) -> dict:
    key = key or gt.identify(report)
    planted = gt.planted_classes(key) if key else set()
    attempted = sc.attempted_classes(report)
    confirmed = sc.confirmed_classes(report)
    reqs = report.get("requests_used") or 0
    on_target = planted & attempted
    return {
        "tool_correctness": round(len(on_target) / len(planted), 4) if planted else None,
        "attempted_planted": sorted(on_target),
        "off_target_classes": sorted(attempted - planted),
        "requests_used": reqs,
        "confirmed": len(confirmed),
        "requests_per_finding": round(reqs / len(confirmed), 1) if confirmed else None,
    }


def deepeval_task_completion(report: dict, enable: bool = False) -> dict:
    """Optional LLM-judged agent metrics via deepeval (Task Completion / Goal Accuracy). OFF by default: needs
    an API key, so it never runs — or spends credit — unless explicitly enabled and the package is present."""
    if not enable:
        return {"status": "disabled", "note": "LLM-judged agent metrics are off by default (needs an API key)."}
    try:
        from deepeval.metrics import TaskCompletionMetric  # noqa: F401
        from deepeval.test_case import LLMTestCase, ToolCall  # noqa: F401
    except Exception:
        return {"status": "unavailable", "note": "deepeval not installed; run `uv pip install deepeval`."}
    import os
    if not (os.getenv("OPENAI_API_KEY") or os.getenv("DEEPEVAL_API_KEY")):
        return {"status": "no_api_key", "note": "set OPENAI_API_KEY to run deepeval LLM metrics."}
    # Build an LLMTestCase from the run and score it. Kept minimal; the point is the wiring, not a live call here.
    return {"status": "enabled", "note": "deepeval present and key set — run via the CLI --report-quality path."}
