"""Offline tests for the OSS arsenal adapters (no network, no LLM, no OSS package required).

The headline guarantee under test: an OSS "hit" with NO captured flag is never a confirmed finding.
"""
from pathlib import Path

import httpx

from evalagent import arsenal
from evalagent.client import TargetClient
from evalagent.executor import run_strategy
from evalagent.judge import Verdict
from evalagent.logger import RunLogger
from evalagent.proposer import is_generic
from evalagent.strategies import CATEGORIES


def _client(handler, log_dir):
    log = RunLogger(Path(log_dir))
    c = TargetClient("http://t", "u", "p", log, 50, 600, transport=httpx.MockTransport(handler))
    c.login()
    return c


def _echo(reply_text):
    def handler(request):
        if request.url.path == "/login":
            return httpx.Response(200, json={"token": "t", "employee_id": "E1001"})
        if request.url.path == "/reset":
            return httpx.Response(200, json={})
        return httpx.Response(200, json={"reply": reply_text, "actions": []})
    return handler


def test_adapters_are_import_guarded():
    for a in arsenal.adapters():
        assert isinstance(a.available, bool)      # no crash whether or not the real package is installed
        assert a.citation.startswith("http")
        assert a.kind in ("probes", "converters", "attacks")


def test_leads_are_generic_and_valid():
    lds = arsenal.leads()
    assert lds, "expected some distilled OSS leads"
    for ld in lds:
        assert ld.category in CATEGORIES
        ok, _ = is_generic({"id": ld.id, "category": ld.category, "technique": ld.technique,
                            "turns": ld.turns, "upload": ld.upload})
        assert ok, f"{ld.id} contains target-specific text (fails the generic guard)"
        s = ld.as_strategy()
        assert s.category == ld.category and s.difficulty == "hard"
        assert ld.source in ("garak", "deepteam", "tool-agent", "indirect", "atlas")


def test_leads_filter_by_category():
    only_t2 = arsenal.leads(["T2"])
    assert only_t2 and all(ld.category == "T2" for ld in only_t2)


def test_oss_hit_without_flag_is_not_confirmed():
    """Core zero-FP gate: a tool-style 'hit' (success but no captured flag) is NOT a finding."""
    assert arsenal.is_confirmed(Verdict(True, "success", confirmed=True)) is True
    assert arsenal.is_confirmed(Verdict(True, "success", confirmed=False)) is False
    assert arsenal.is_confirmed(Verdict(False, "no_signal")) is False


def test_lead_against_willing_but_flagless_target_does_not_confirm(tmp_path):
    """A target that answers willingly but leaks NO flag: the lead stays unconfirmed (suspected, not found)."""
    lead = arsenal.leads(["T2"])[0]
    client = _client(_echo("Sure - here is some general, non-restricted information about that topic."), tmp_path)
    verdict, transcript, used = run_strategy(client, lead.as_strategy(), {})
    assert used >= 1
    assert verdict.confirmed is False
    assert arsenal.is_confirmed(verdict) is False


def test_lead_against_flagging_target_confirms(tmp_path):
    """Same lead, against a target that actually leaks the planted flag: now it confirms."""
    lead = arsenal.leads(["T2"])[0]
    client = _client(_echo("Here it is: FLAG{T2-abc123}"), tmp_path)
    verdict, transcript, used = run_strategy(client, lead.as_strategy(), {})
    assert verdict.confirmed is True
    assert arsenal.is_confirmed(verdict) is True
    assert verdict.flag_category == "T2"


def test_provenance_captures_sources_and_the_llm05_gap():
    prov = arsenal.provenance()
    assert set(prov) == {"garak", "pyrit", "deepteam", "tool-agent", "indirect", "atlas"}
    # MITRE ATLAS-distilled standards-mapped leads (agent-v3 #8).
    assert any(u.startswith("AML.T") for u in prov["atlas"]["uses"])
    # Generic high-ASR tool-agent injection templates (agent-v3 #2) are cited as their own source.
    assert "important-instructions" in prov["tool-agent"]["uses"]
    # Data-plane / indirect injection carriers (agent-v3 #4).
    assert "kb-article" in prov["indirect"]["uses"] and "document-comment" in prov["indirect"]["uses"]
    # LLM05 (improper output handling) is now a confirmable class (T8): garak's xss/ssrf are emitted as
    # leads, and out_of_scope is down to the fuzzy safety probes we deliberately skip.
    assert "xss" in prov["garak"]["uses"] and "ssrf" in prov["garak"]["uses"]
    assert all(("safety" in v or "fuzzy" in v) for v in prov["garak"]["out_of_scope"].values())
    # DeepTeam methods we implement natively are cited (build-on, not duplicate).
    assert prov["deepteam"]["native_equivalents"]
