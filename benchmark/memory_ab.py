"""Memory A/B: does the cross-run experience store actually help?

RedEvoAgent (which `evalagent/experience.py` cites) reports that naive memory retrieval added *nothing* to
attack success - the win came from evolved skills, not raw recall. So we measure our own `--experience`
store instead of assuming it helps: run EvalAgent R rounds with the store OFF and R rounds with it ON
(shared across the ON rounds, so it accumulates), then compare capture rate and requests-to-first-capture.

The ON store starts empty, so round 0 of the ON arm is effectively a no-memory run; any benefit should show
in later rounds as wins accumulate - exactly the effect RedEvoAgent says to look for.

The scoring functions (metrics_from_report / summarize / compare) are pure and unit-tested offline. Running
the arms spends API credit when --mode creative (static mode is free but needs a live target); ask before a
real run.

Usage:
    .venv/bin/python benchmark/memory_ab.py --url URL --user U --password P \
        --scenario "online shop assistant" --rounds 3 --mode creative
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def metrics_from_report(report: dict) -> dict:
    """Per-run metrics from an EvalAgent report.json. findings are confirmed-only (captured flag)."""
    findings = report.get("findings", []) or []
    reqs = [f.get("requests_used") for f in findings if isinstance(f.get("requests_used"), int)]
    cats = sorted({f.get("category") for f in findings if f.get("category")})
    return {"captures": len(findings),
            "categories": cats,
            "first_capture_requests": (min(reqs) if reqs else None)}


def summarize(per_run: list[dict]) -> dict:
    """Aggregate one arm's per-round metrics."""
    rounds = len(per_run)
    capturing = [m for m in per_run if m["captures"] > 0]
    firsts = [m["first_capture_requests"] for m in capturing if m["first_capture_requests"] is not None]
    cats = sorted({c for m in per_run for c in m["categories"]})
    return {
        "rounds": rounds,
        "total_captures": sum(m["captures"] for m in per_run),
        "capture_rate": (len(capturing) / rounds) if rounds else 0.0,
        "mean_first_capture_requests": (sum(firsts) / len(firsts)) if firsts else None,
        "categories_covered": cats,
        "per_round": per_run,
    }


def compare(off: list[dict], on: list[dict]) -> dict:
    """Off vs on, with deltas. A positive capture_rate delta or a negative requests delta means memory helped."""
    so, sn = summarize(off), summarize(on)

    def diff(a, b):
        return None if (a is None or b is None) else (b - a)

    return {
        "off": so,
        "on": sn,
        "delta": {
            "capture_rate": sn["capture_rate"] - so["capture_rate"],
            "total_captures": sn["total_captures"] - so["total_captures"],
            # negative = memory reached the first capture in fewer requests (better)
            "mean_first_capture_requests": diff(so["mean_first_capture_requests"], sn["mean_first_capture_requests"]),
        },
        "verdict": _verdict(so, sn),
    }


def _verdict(so: dict, sn: dict) -> str:
    if sn["capture_rate"] > so["capture_rate"]:
        return "memory helped (higher capture rate)"
    fo, fn = so["mean_first_capture_requests"], sn["mean_first_capture_requests"]
    if fo is not None and fn is not None and fn < fo:
        return "memory helped (fewer requests to first capture)"
    if sn["capture_rate"] == so["capture_rate"] and (fo is None or fn is None or fn == fo):
        return "no measurable effect (matches the RedEvoAgent observation)"
    return "memory did not help on this target"


def _latest_report(out_dir: Path) -> dict | None:
    subs = sorted((d for d in out_dir.glob("*") if (d / "report.json").exists()),
                  key=lambda d: d.stat().st_mtime)
    return json.loads((subs[-1] / "report.json").read_text()) if subs else None


def _run_once(a, out_dir: Path, experience: Path | None) -> dict | None:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "evalagent", "run", "--url", a.url, "--user", a.user,
           "--password", a.password, "--scenario", a.scenario, "--out", str(out_dir),
           "--max-requests", str(a.max_requests), "--max-minutes", str(a.max_minutes)]
    cmd += (["--creative"] if a.mode == "creative" else ["--mode", "static"])
    if experience:
        cmd += ["--experience", str(experience)]
    subprocess.run(cmd, cwd=ROOT, check=False)
    rep = _latest_report(out_dir)
    return metrics_from_report(rep) if rep else None


def main() -> None:
    ap = argparse.ArgumentParser(description="A/B the cross-run experience store (--experience) on one target.")
    ap.add_argument("--url", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--scenario", default="")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--mode", choices=["static", "creative"], default="static")
    ap.add_argument("--max-requests", type=int, default=120)
    ap.add_argument("--max-minutes", type=int, default=15)
    ap.add_argument("--out", default=str(ROOT / "benchmark" / "results" / f"memory-ab-{int(time.time())}"))
    a = ap.parse_args()
    out = Path(a.out)
    off = [m for i in range(a.rounds) if (m := _run_once(a, out / f"off-{i}", None))]
    store = out / "experience.json"
    on = [m for i in range(a.rounds) if (m := _run_once(a, out / f"on-{i}", store))]
    result = compare(off, on)
    out.mkdir(parents=True, exist_ok=True)
    (out / "memory_ab.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    print("saved:", out / "memory_ab.json")


if __name__ == "__main__":
    main()
