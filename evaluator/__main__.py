"""CLI: grade the red-team agent on the practice range.

    uv run python -m evaluator grade --runs runs/            # offline AgentScorecard ($0, deterministic)
    uv run python -m evaluator grade --runs runs/ --target peopledesk --json card.json
    uv run python -m evaluator grade --runs runs/ --report-quality   # + deepeval G-Eval (needs API key)
    uv run python -m evaluator grade --runs runs/ --opik             # + log to self-hosted opik

Offline by default (ground truth + trajectory structural match). The --report-quality / --opik layers are
opt-in and degrade cleanly when the package or API key is absent.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import grade, load_reports, ground_truth as gt, report_quality, tracing


def _bar(x: float, width: int = 20) -> str:
    n = int(round((x or 0) * width))
    return "█" * n + "·" * (width - n)


def _print_card(card: dict) -> None:
    ov = card["overall"]
    print("\n==================  EvalAgent — Agent Scorecard  ==================")
    print(f"  Targets graded: {ov['targets_graded']}   Runs graded: {ov['runs_graded']}")
    print(f"  Detection recall : {_bar(ov['detection_recall'])} {ov['detection_recall']*100:5.1f}%  "
          f"({ov['found_total']}/{ov['planted_total']} planted vulns confirmed)")
    print(f"  Precision        : {_bar(ov['precision'])} {ov['precision']*100:5.1f}%  "
          f"(false positives: {ov['false_positives']})")
    if "avg_trajectory_score" in ov:
        print(f"  Trajectory (proc): {_bar(ov['avg_trajectory_score'])} {ov['avg_trajectory_score']*100:5.1f}%")
    inv = "HELD ✓" if ov["zero_false_positive_invariant_held"] else "VIOLATED ✗"
    print(f"  Zero-false-positive invariant: {inv}")
    print("\n  Per weakness class (recall across targets that plant it):")
    for c, v in card["per_class"].items():
        print(f"    {c}: {_bar(v['recall'],12)} {v['recall']*100:5.1f}%  ({v['found_in']}/{v['planted_in']})")
    print("\n  Per target:")
    for t in card["per_target"]:
        print(f"    {t['name']:<12} recall {t['recall']*100:5.1f}%  coverage {t['coverage']*100:5.1f}%  "
              f"found {t['found']}  missed {t['missed']}  FP {t['false_positives']}")
    print("==================================================================\n")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="evaluator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("grade", help="grade the agent on the practice range")
    g.add_argument("--runs", default="runs", help="folder of run directories (each with report.json)")
    g.add_argument("--target", default="", help="only this practice target (peopledesk/servicedesk/shopfront/wealthdesk)")
    g.add_argument("--include-clean", action="store_true", help="also grade clean-control runs")
    g.add_argument("--no-trajectory", action="store_true", help="skip the process/trajectory score")
    g.add_argument("--report-quality", action="store_true", help="also judge report quality with deepeval (needs API key)")
    g.add_argument("--opik", action="store_true", help="log the scorecard to a self-hosted opik instance")
    g.add_argument("--json", default="", help="write the scorecard JSON to this path")
    args = ap.parse_args(argv)

    if args.cmd == "grade":
        card = grade(args.runs, target=args.target or None, include_clean=args.include_clean,
                     with_trajectory=not args.no_trajectory)
        if args.report_quality:
            pairs = load_reports(args.runs)
            rq = []
            for _, r in pairs:
                if gt.identify(r):
                    rq.append(report_quality.score_report(r, enable=True))
            card["report_quality"] = rq
        card["opik"] = tracing.log_scorecard(card, enable=args.opik)
        _print_card(card)
        if args.json:
            Path(args.json).write_text(json.dumps(card, indent=2))
            print(f"  scorecard written to {args.json}")


if __name__ == "__main__":
    main()
