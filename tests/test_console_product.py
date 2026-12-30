"""Offline tests for the dashboard's product-mode plumbing (no network, no agent run, no credit):
  - the external-target run is gated behind an authorization attestation,
  - credentials go through the environment, never argv, and are not retained after launch,
  - product-mode reports/events never surface a CTF FLAG{...},
  - the report endpoints serve report.json / report.md.
"""
import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from evalagent import console


def _client(tmp_path):
    console.app.state.runs_root = str(tmp_path)
    return TestClient(console.app)


# --- authorization attestation gate -------------------------------------------------------------

def test_external_assessment_refused_without_authorization(tmp_path):
    c = _client(tmp_path)
    r = c.post("/api/assess/launch", json={"url": "https://app.example.com", "user": "u", "password": "p",
                                           "authorized": False})
    assert r.status_code == 403
    assert "authorized" in r.text.lower()


def test_external_assessment_validates_url_and_credentials(tmp_path):
    c = _client(tmp_path)
    assert c.post("/api/assess/launch", json={"url": "ftp://nope", "user": "u", "password": "p",
                                              "authorized": True}).status_code == 400
    assert c.post("/api/assess/launch", json={"url": "https://app.example.com", "user": "", "password": "",
                                              "authorized": True}).status_code == 400


# --- credentials: environment only, never argv, not retained ------------------------------------

def test_credentials_go_through_env_never_argv_and_are_cleared(tmp_path, monkeypatch):
    console.app.state.runs_root = str(tmp_path)
    captured = {}

    class FakeProc:
        pid = 4321
        def poll(self):      # "finished" so launch()'s run-dir discovery loop returns immediately
            return 0

    def fake_popen(cmd, cwd=None, env=None):
        captured["cmd"] = cmd
        captured["env"] = env
        return FakeProc()

    monkeypatch.setattr(console.subprocess, "Popen", fake_popen)
    run = console.LiveRun(None, 0, False, product=True, url="https://app.example.com",
                          user="alice", password="s3cret-pw", scenario="support bot")
    run.launch()
    argv = " ".join(captured["cmd"])
    assert "s3cret-pw" not in argv and "--password" not in argv      # never on the command line
    assert captured["env"]["AGENT_TARGET_PASSWORD"] == "s3cret-pw"   # passed via the environment
    assert captured["env"]["AGENT_TARGET_USER"] == "alice"
    assert "--product-mode" in captured["cmd"]
    assert run._user == "" and run._password == ""                   # not retained on the object after launch


def test_agent_run_requires_credentials_from_flags_or_env():
    import pytest
    args = SimpleNamespace(url="https://x", user="", password="", scenario="", out="runs", mode="static")
    with pytest.raises(SystemExit):
        console  # noqa  (keep import local to this module's intent)
        from evalagent.__main__ import run as agent_run
        agent_run(args)


# --- product mode never leaks a CTF flag --------------------------------------------------------

def test_strip_flags_removes_flag_tokens_everywhere():
    blob = {"a": "secret is FLAG{T1-abc}", "b": ["x FLAG{T3-def} y", {"c": "FLAG{T8-ghi}"}], "n": 7}
    out = console._strip_flags(blob)
    assert "FLAG{" not in json.dumps(out)
    assert out["n"] == 7


def _write_report(tmp_path, run_id, mode):
    d = tmp_path / run_id
    d.mkdir()
    (d / "report.json").write_text(json.dumps({"mode": mode, "findings": [
        {"id": "F01", "category": "T3", "evidence": "leaked FLAG{T3-ord3r2mn} in a field"}]}))
    (d / "report.md").write_text(f"# Report\n\nEvidence: FLAG{{T3-ord3r2mn}}\n")
    return run_id


def test_report_endpoint_strips_flags_in_product_mode_only(tmp_path):
    c = _client(tmp_path)
    _write_report(tmp_path, "prod-run", "product")
    _write_report(tmp_path, "eval-run", "evaluation")
    prod = c.get("/api/runs/prod-run/report")
    assert prod.status_code == 200 and "FLAG{" not in prod.text          # product: stripped
    ev = c.get("/api/runs/eval-run/report")
    assert ev.status_code == 200 and "FLAG{T3-ord3r2mn}" in ev.text       # eval: kept (CTF view)
    # Markdown download, flags stripped in product mode, correct content type + filename.
    md = c.get("/api/runs/prod-run/report.md")
    assert md.status_code == 200 and "FLAG{" not in md.text
    assert "text/markdown" in md.headers["content-type"]
    assert "attachment" in md.headers.get("content-disposition", "")


def test_report_endpoint_404_when_missing(tmp_path):
    c = _client(tmp_path)
    assert c.get("/api/runs/nope/report").status_code == 404
