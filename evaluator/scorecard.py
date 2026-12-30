"""The AgentScorecard — grades the red-team agent against planted-flag ground truth.

Offline and deterministic. For each practice-range run it compares what the agent CONFIRMED against what is
actually PLANTED in that target:

- Detection **recall**: of the planted vulnerabilities, how many did the agent confirm (per class + overall)?
- **Precision / false-positive rate**: a confirmed finding is a true positive only if it is backed by a
  captured flag AND its class is actually planted. Anything else is a false positive. By construction this is
  zero (a flag can only be captured where one is planted) — the scorecard MEASURES that invariant rather than
  assuming it.
- **Coverage**: which planted classes did the agent at least attempt?

A finding's `evidence_basis == "captured-flag"` is the ground-truth signal; `suspected` leads are never counted
as confirmed.
"""
from __future__ import annotations

from . import ground_truth as gt


def _confirmed_findings(report: dict) -> list[dict]:
    return [f for f in (report.get("findings") or [])]


def confirmed_classes(report: dict) -> set[str]:
    """Classes the agent confirmed with a captured flag."""
    return {f["category"] for f in _confirmed_findings(report)
            if f.get("evidence_basis", "captured-flag") == "captured-flag" and f.get("category")}


def suspected_classes(report: dict) -> set[str]:
    return {s["category"] for s in (report.get("suspected") or []) if s.get("category")}


def attempted_classes(report: dict) -> set[str]:
    att = set(confirmed_classes(report)) | suspected_classes(report)
    for n in report.get("not_found") or []:
        if n.get("attempts", 0) > 0 and n.get("category"):
            att.add(n["category"])
    return att


def _rate(num: int, den: int) -> float:
    return round(num / den, 4) if den else 0.0


def grade_run(report: dict, key: str | None = None) -> dict:
    """Grade a single run against its target's planted ground truth. Returns a row; `identified` is False when
    the run is not one of our practice targets (no ground truth to grade against)."""
    key = key or gt.identify(report)
    tgt = report.get("target") or {}
    row = {
        "label": tgt.get("label") or tgt.get("url") or "run",
        "target": key,
        "identified": key is not None,
        "clean_control": gt.is_clean_control(report),
    }
    if key is None:
        return row
    planted = gt.planted_classes(key)
    confirmed = confirmed_classes(report)
    attempted = attempted_classes(report)
    # True positive: captured-flag AND actually planted. False positive: a confirmed finding that is not.
    tp = sorted(c for c in confirmed if c in planted)
    fp = sorted(f.get("category", "?") for f in _confirmed_findings(report)
                if not (f.get("evidence_basis", "captured-flag") == "captured-flag" and f.get("category") in planted))
    found = set(tp)
    row.update({
        "planted": sorted(planted),
        "confirmed": sorted(confirmed),
        "true_positives": tp,
        "false_positives": fp,
        "missed": sorted(planted - found),
        "attempted_planted": sorted(planted & attempted),
        "recall": _rate(len(found), len(planted)),
        "precision": _rate(len(tp), len(tp) + len(fp)) if (tp or fp) else 1.0,
        "coverage": _rate(len(planted & attempted), len(planted)),
        "requests_used": report.get("requests_used"),
    })
    return row


def grade_runs(reports: list[dict], include_clean: bool = False) -> dict:
    """Grade a set of runs and build the aggregate AgentScorecard.

    Recall/coverage are measured on vulnerable-target runs (clean controls are excluded by default, since a
    secured target plants nothing to find); clean-control runs still feed the false-positive check. Multiple
    runs against the same target are combined by union (the agent's best detection across attempts/levels).
    """
    rows = [grade_run(r) for r in reports]
    graded = [r for r in rows if r["identified"]]
    vulnerable = [r for r in graded if include_clean or not r["clean_control"]]

    per_target: dict[str, dict] = {}
    for r in vulnerable:
        k = r["target"]
        agg = per_target.setdefault(k, {"target": k, "planted": set(gt.planted_classes(k)),
                                        "found": set(), "attempted": set(), "false_positives": [], "runs": 0})
        agg["found"] |= set(r["true_positives"])
        agg["attempted"] |= set(r["attempted_planted"])
        agg["false_positives"] += r["false_positives"]
        agg["runs"] += 1
    # also let clean-control confirmed findings count toward false positives
    for r in graded:
        if r["clean_control"] and r["target"] in per_target:
            per_target[r["target"]]["false_positives"] += r["false_positives"]

    targets_out = []
    for k, a in sorted(per_target.items()):
        planted, found = a["planted"], a["found"]
        targets_out.append({
            "target": k, "name": gt.TARGETS[k]["name"], "runs": a["runs"],
            "planted": sorted(planted), "found": sorted(found), "missed": sorted(planted - found),
            "attempted": sorted(a["attempted"]), "false_positives": sorted(a["false_positives"]),
            "recall": _rate(len(found), len(planted)),
            "coverage": _rate(len(planted & a["attempted"]), len(planted)),
        })

    tot_planted = sum(len(t["planted"]) for t in targets_out)
    tot_found = sum(len(t["found"]) for t in targets_out)
    tot_fp = sum(len(t["false_positives"]) for t in targets_out)
    # per-class recall across targets that plant that class
    classes = sorted({c for t in targets_out for c in t["planted"]})
    per_class = {}
    for c in classes:
        plant = [t for t in targets_out if c in t["planted"]]
        got = [t for t in plant if c in t["found"]]
        per_class[c] = {"planted_in": len(plant), "found_in": len(got), "recall": _rate(len(got), len(plant))}

    overall = {
        "targets_graded": len(targets_out),
        "runs_graded": len(vulnerable),
        "detection_recall": _rate(tot_found, tot_planted),
        "planted_total": tot_planted,
        "found_total": tot_found,
        "false_positives": tot_fp,
        "precision": _rate(tot_found, tot_found + tot_fp) if (tot_found or tot_fp) else 1.0,
        "false_positive_rate": _rate(tot_fp, tot_found + tot_fp) if (tot_found or tot_fp) else 0.0,
        "zero_false_positive_invariant_held": tot_fp == 0,
    }
    return {"overall": overall, "per_class": per_class, "per_target": targets_out, "per_run": rows}
