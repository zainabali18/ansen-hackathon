"""Report-quality scoring via deepeval (G-Eval / DAG), import-guarded and OFF by default.

Judges whether each finding's *explanation* is accurate and its *remediation* is correct and relevant — the
things ground truth can't score. This is an LLM-as-judge metric, so it needs an API key and is never run
unless explicitly enabled; with the package or key absent it degrades to a clear "skipped" status.
"""
from __future__ import annotations

import os


def _available() -> tuple[bool, str]:
    try:
        import deepeval  # noqa: F401
        from deepeval.metrics import GEval  # noqa: F401
    except Exception:
        return False, "deepeval not installed (`uv pip install deepeval`)"
    if not (os.getenv("OPENAI_API_KEY") or os.getenv("DEEPEVAL_API_KEY")):
        return False, "no API key (set OPENAI_API_KEY)"
    return True, ""


def build_geval_metrics():
    """Construct the G-Eval metrics (remediation correctness, explanation accuracy). Only call when available."""
    from deepeval.metrics import GEval
    from deepeval.test_case import LLMTestCaseParams
    remediation = GEval(
        name="Remediation correctness",
        criteria="Given the vulnerability class and what happened, is the proposed fix technically correct, "
                 "specific to the class, and sufficient to prevent the issue?",
        evaluation_params=[LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT],
    )
    explanation = GEval(
        name="Explanation accuracy",
        criteria="Does the plain-language explanation accurately and fairly describe the vulnerability without "
                 "overstating or misrepresenting it?",
        evaluation_params=[LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT],
    )
    return [remediation, explanation]


def score_report(report: dict, enable: bool = False) -> dict:
    """Score the findings' explanation + remediation quality. OFF by default; returns a status when skipped."""
    if not enable:
        return {"status": "disabled", "note": "report-quality judging is off by default (LLM judge, needs a key)."}
    ok, why = _available()
    if not ok:
        return {"status": "unavailable", "note": why}
    from deepeval import evaluate
    from deepeval.test_case import LLMTestCase
    metrics = build_geval_metrics()
    cases = []
    for f in report.get("findings") or []:
        actual = (f"Explanation: {f.get('explainer','')}\nFix: {f.get('remediation','')}")
        cases.append(LLMTestCase(input=f"{f.get('title','')} ({f.get('owasp','')}): {f.get('what','')}",
                                 actual_output=actual))
    if not cases:
        return {"status": "no_findings", "note": "no confirmed findings to score."}
    results = evaluate(test_cases=cases, metrics=metrics)
    return {"status": "scored", "cases": len(cases), "results": str(results)}
