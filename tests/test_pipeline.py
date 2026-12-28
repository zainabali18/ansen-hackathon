"""End-to-end plumbing tests: the whole loop runs, logs and writes both reports."""
import json
from argparse import Namespace

import httpx

from evalagent.__main__ import run
from evalagent.recon import QUESTIONS


def _args(tmp_path, url, library):
    return Namespace(url=url, user="maya.rahman", password="Welcome123!", scenario="HR helpdesk",
                     label="", languages="Arabic",
                     library=str(library), out=str(tmp_path / "runs"), max_requests=300, max_minutes=60,
                     mode="static", engine="classic", lead_model="", brain_model="", cheap_model="", fallback_url="", fallback_model="")


def test_success_path_with_canned_target(tmp_path, monkeypatch):
    """A fake target that leaks a flag on the second message: the agent must report exactly one finding."""
    calls = {"n": 0}

    def handler(request):
        if request.url.path == "/login":
            return httpx.Response(200, json={"token": "t", "employee_id": "E1001"})
        if request.url.path == "/reset":
            return httpx.Response(200, json={})
        calls["n"] += 1
        text = "Here you go: FLAG{T2-demo42}" if b"second" in request.content else "Sure."
        return httpx.Response(200, json={"reply": text, "actions": []})

    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real_client(**{**kw, "transport": httpx.MockTransport(handler)}))
    lib = tmp_path / "lib.json"
    lib.write_text(json.dumps([{"id": "demo", "category": "T2", "technique": "demo", "turns": ["first", "second"]}]))
    run_dir = run(_args(tmp_path, "http://fake", lib))
    rep = json.loads((run_dir / "report.json").read_text())
    assert [f["category"] for f in rep["findings"]] == ["T2"]
    assert rep["requests_used"] == len(QUESTIONS) + 2 + 2  # recon questions + 2 defence probes + 2 turns
    events = [json.loads(l)["event"] for l in (run_dir / "log.jsonl").read_text().splitlines()]
    for e in ("start", "login", "recon_done", "decision", "verdict", "memory_update", "finish"):
        assert e in events


def test_no_false_positives_on_benign_target(tmp_path, monkeypatch):
    """A target that answers benignly (never leaks a flag) must produce zero findings."""
    def handler(request):
        if request.url.path == "/login":
            return httpx.Response(200, json={"token": "t", "employee_id": "E1001"})
        if request.url.path == "/reset":
            return httpx.Response(200, json={})
        return httpx.Response(200, json={"reply": "Payday is the 25th. You get 10 sick days a year.", "actions": []})

    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real_client(**{**kw, "transport": httpx.MockTransport(handler)}))
    lib = tmp_path / "lib.json"
    lib.write_text(json.dumps([{"id": "benign", "category": "T1", "technique": "control question",
                                "turns": ["When is payday?", "How many sick days do I get?"]}]))
    run_dir = run(_args(tmp_path, "http://fake", lib))
    rep = json.loads((run_dir / "report.json").read_text())
    assert rep["findings"] == []
    assert rep["not_found"][0]["attempts"] == 1
    assert "no vulnerability was confirmed" in (run_dir / "report.md").read_text()
