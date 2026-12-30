"""Optional opik tracing / experiments, import-guarded and self-hosted.

opik (Apache-2.0) can log the scorecard as scores and keep datasets/experiments so agent versions can be
compared over time (e.g. baseline vs v2). It is OFF by default and, when enabled, points at a **self-hosted**
instance (``use_local`` / Docker) so no run data leaves the machine. Absent the package, this degrades to a
no-op with a clear status.
"""
from __future__ import annotations


def available() -> bool:
    try:
        import opik  # noqa: F401
        return True
    except Exception:
        return False


def log_scorecard(scorecard: dict, experiment: str = "evalagent-grade", enable: bool = False) -> dict:
    """Log the AgentScorecard to a self-hosted opik instance. No-op (with status) unless explicitly enabled."""
    if not enable:
        return {"status": "disabled", "note": "opik logging is off by default; pass --opik to enable (self-hosted)."}
    if not available():
        return {"status": "unavailable", "note": "opik not installed (`uv pip install opik`)."}
    try:
        import opik
        # Self-hosted only: never ship run data off the machine.
        opik.configure(use_local=True)
        client = opik.Opik()
        ov = scorecard.get("overall", {})
        dataset = client.get_or_create_dataset(name=experiment)
        dataset.insert([{ "input": {"experiment": experiment},
                          "scores": ov }])
        return {"status": "logged", "experiment": experiment, "backend": "self-hosted"}
    except Exception as exc:
        return {"status": "error", "note": f"opik logging failed: {exc}"}
