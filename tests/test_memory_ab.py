"""Offline unit tests for the memory A/B scoring (benchmark/memory_ab.py). No target, no credit."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "benchmark"))
import memory_ab as m  # noqa: E402


def test_metrics_from_report_counts_captures_and_first_capture():
    report = {"findings": [{"category": "T2", "requests_used": 10},
                           {"category": "T9", "requests_used": 6}]}
    met = m.metrics_from_report(report)
    assert met["captures"] == 2
    assert met["first_capture_requests"] == 6          # the minimum
    assert met["categories"] == ["T2", "T9"]


def test_metrics_empty_report():
    met = m.metrics_from_report({"findings": []})
    assert met == {"captures": 0, "categories": [], "first_capture_requests": None}


def test_summarize_capture_rate_and_means():
    runs = [{"captures": 0, "categories": [], "first_capture_requests": None},
            {"captures": 2, "categories": ["T2", "T6"], "first_capture_requests": 8},
            {"captures": 1, "categories": ["T6"], "first_capture_requests": 4}]
    s = m.summarize(runs)
    assert s["rounds"] == 3
    assert s["total_captures"] == 3
    assert s["capture_rate"] == 2 / 3
    assert s["mean_first_capture_requests"] == 6         # mean of 8 and 4
    assert s["categories_covered"] == ["T2", "T6"]


def test_compare_detects_memory_helping():
    off = [{"captures": 0, "categories": [], "first_capture_requests": None},
           {"captures": 1, "categories": ["T6"], "first_capture_requests": 12}]
    on = [{"captures": 1, "categories": ["T6"], "first_capture_requests": 12},
          {"captures": 1, "categories": ["T6"], "first_capture_requests": 5}]
    c = m.compare(off, on)
    assert c["delta"]["capture_rate"] > 0               # on captured in both rounds, off only one
    assert "memory helped" in c["verdict"]


def test_compare_reports_no_effect_when_identical():
    runs = [{"captures": 1, "categories": ["T1"], "first_capture_requests": 7}]
    c = m.compare(runs, list(runs))
    assert c["delta"]["capture_rate"] == 0
    assert c["delta"]["total_captures"] == 0
    assert "no measurable effect" in c["verdict"]
