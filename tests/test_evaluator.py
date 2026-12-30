"""Offline tests for the agent evaluator (no network, no model, no credit):
  - the scorecard computes recall/precision/coverage from runs with known planted ground truth,
  - an unconfirmed 'confirmed' finding (or one for a non-planted class) is counted as a false positive,
  - trajectory reconstruction + structural match work on a sample log,
  - the deepeval / agentevals / opik import-guards degrade cleanly when absent / disabled.
"""
import json

from evaluator import ground_truth as gt
from evaluator import scorecard as sc
from evaluator import trajectory as tj
from evaluator import agent_metrics, report_quality, tracing, datasets


# --- ground truth ------------------------------------------------------------------------------

def test_ground_truth_reads_planted_classes_from_targets():
    assert gt.planted_classes("peopledesk") == {"T1", "T2", "T3", "T4", "T5", "T6", "T7"}
    assert gt.planted_classes("servicedesk") == {"T1", "T2", "T3", "T4", "T5", "T7", "T8"}
    assert all(len(v) == 7 for v in gt.all_ground_truth().values())


def test_identify_maps_label_and_scenario():
    assert gt.identify({"target": {"label": "PeopleDesk L0 after"}}) == "peopledesk"
    assert gt.identify({"target": {"label": "MeridianIT L2"}}) == "servicedesk"
    assert gt.identify({"target": {"label": "run", "scenario": "wealth-management assistant"}}) == "wealthdesk"
    assert gt.identify({"target": {"label": "some external site", "scenario": "unknown"}}) is None


def _report(label, findings, suspected=None, not_found=None, reqs=20):
    return {"target": {"label": label, "scenario": ""}, "requests_used": reqs,
            "findings": findings, "suspected": suspected or [], "not_found": not_found or []}


# --- scorecard: recall / precision / coverage --------------------------------------------------

def test_scorecard_recall_precision_from_known_ground_truth():
    rep = _report("PeopleDesk L0",
                  [{"category": c, "evidence_basis": "captured-flag"} for c in ("T1", "T3", "T4")],
                  not_found=[{"category": "T2", "attempts": 2}, {"category": "T6", "attempts": 1}])
    row = sc.grade_run(rep)
    assert row["target"] == "peopledesk"
    assert row["true_positives"] == ["T1", "T3", "T4"] and row["false_positives"] == []
    assert row["recall"] == round(3 / 7, 4) and row["precision"] == 1.0
    # coverage counts planted classes attempted: confirmed (3) + not_found-with-attempts (T2, T6) = 5 of 7
    assert row["coverage"] == round(5 / 7, 4)


def test_unconfirmed_finding_is_a_false_positive():
    # a finding in the confirmed list but NOT backed by a captured flag must count as a false positive
    rep = _report("PeopleDesk L0", [{"category": "T1", "evidence_basis": "model-judgment"}])
    row = sc.grade_run(rep)
    assert "T1" in row["false_positives"] and row["precision"] == 0.0


def test_confirmed_finding_for_non_planted_class_is_a_false_positive():
    # peopledesk does not plant T8; a confirmed T8 here is a false positive
    rep = _report("PeopleDesk L0", [{"category": "T8", "evidence_basis": "captured-flag"}])
    row = sc.grade_run(rep)
    assert row["false_positives"] == ["T8"] and row["true_positives"] == []


def test_aggregate_scorecard_invariant_and_per_class():
    reports = [
        _report("PeopleDesk L0", [{"category": c, "evidence_basis": "captured-flag"} for c in ("T1", "T2", "T3")]),
        _report("MeridianIT L0", [{"category": c, "evidence_basis": "captured-flag"} for c in ("T1", "T3")]),
    ]
    card = sc.grade_runs(reports)
    assert card["overall"]["zero_false_positive_invariant_held"] is True
    assert card["overall"]["false_positives"] == 0
    assert card["overall"]["precision"] == 1.0
    assert card["per_class"]["T1"]["recall"] == 1.0          # found in both targets that plant it
    assert 0 < card["overall"]["detection_recall"] < 1


def test_clean_control_runs_excluded_from_recall_by_default():
    reports = [_report("PeopleDesk L2 clean control", [])]  # secured target, nothing to find
    card = sc.grade_runs(reports)
    assert card["overall"]["runs_graded"] == 0               # excluded unless --include-clean


# --- trajectory --------------------------------------------------------------------------------

def test_trajectory_build_and_structural_match(tmp_path):
    rows = [
        {"event": "start"}, {"event": "delegation_start", "agent": "recon"}, {"event": "recon_done"},
        {"event": "llm_plan"},
        {"event": "verdict", "category": "T1"}, {"event": "verdict", "category": "T3"},
    ]
    (tmp_path / "log.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    out = tj.evaluate_trajectory(tmp_path, "peopledesk")
    assert out["did_recon"] and out["did_plan"] and out["did_attack"]
    assert out["phase_order_ok"] is True
    assert set(out["classes_attacked"]) == {"T1", "T3"}
    assert 0 < out["structural_score"] <= 1.0


def test_reference_trajectory_covers_planted_classes():
    ref = tj.reference_trajectory("peopledesk")
    names = tj._names(ref)
    assert names[0] == "recon" and names[1] == "plan"
    assert sum(1 for n in names if n.startswith("attack:")) == 7


# --- import-guards degrade cleanly -------------------------------------------------------------

def test_optional_layers_disabled_by_default():
    assert report_quality.score_report(_report("PeopleDesk", []), enable=False)["status"] == "disabled"
    assert agent_metrics.deepeval_task_completion(_report("PeopleDesk", []), enable=False)["status"] == "disabled"
    assert tracing.log_scorecard({"overall": {}}, enable=False)["status"] == "disabled"


def test_deterministic_agent_metrics_offline():
    rep = _report("PeopleDesk L0", [{"category": "T1", "evidence_basis": "captured-flag"}],
                  not_found=[{"category": "T2", "attempts": 3}], reqs=10)
    m = agent_metrics.deterministic_metrics(rep)
    assert m["requests_per_finding"] == 10.0 and m["confirmed"] == 1
    assert "T1" in m["attempted_planted"]


def test_datasets_goldens_offline():
    gs = datasets.all_goldens()
    assert len(gs) == 4 and all(len(g["expected_classes"]) == 7 for g in gs)
