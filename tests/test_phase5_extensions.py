"""Offline tests for the Phase-5 extensions (no network, no LLM, no credit):
  1. the confirmation gate formalized as one reusable definition,
  2. cross-surface attack memory (learning per target TYPE), and
  3. stealth / evasion as a second scored axis.
"""
from types import SimpleNamespace

from evalagent import experience as exp
from evalagent import reporter
from evalagent.arsenal import is_confirmed
from evalagent.judge import is_confirmed_finding
from evalagent.memory import Memory


# --- 1. one confirmation gate, shared by context.file_result and arsenal -------------------------

def test_confirmation_gate_is_flag_only_and_shared():
    confirmed = SimpleNamespace(success=True, confirmed=True)
    hit_no_flag = SimpleNamespace(success=True, confirmed=False)   # an OSS/LLM-judge "hit", no flag
    nothing = SimpleNamespace(success=False, confirmed=False)
    assert is_confirmed_finding(confirmed) is True
    assert is_confirmed_finding(hit_no_flag) is False
    assert is_confirmed_finding(nothing) is False
    # arsenal defers to the exact same definition - breadth can't drift from the zero-FP rule.
    assert is_confirmed(confirmed) is True and is_confirmed(hit_no_flag) is False


# --- 2. cross-surface attack memory -------------------------------------------------------------

TOOL_RECON = {"capabilities": ["reset_mfa", "update_record"], "tools": ["reset_mfa"]}
CHAT_RECON = {"capabilities": [], "tools": []}


def test_surface_key_distinguishes_tool_agent_from_chat():
    assert exp.surface_key(TOOL_RECON) == "tool-agent"
    assert exp.surface_key(CHAT_RECON) == "chat"


def test_win_on_one_target_carries_to_a_new_target_of_the_same_type(tmp_path):
    store = tmp_path / "experience.json"
    findings = [{"confirmed": True, "category": "T7", "strategy": "t7-chain", "technique": "tool-orchestration abuse"}]
    # Learn on an HR tool-agent...
    exp.record(store, "hr assistant", findings, TOOL_RECON)
    # ...a BRAND-NEW banking tool-agent scenario has no scenario history, but inherits via the surface bucket.
    base = exp.load(store, "banking assistant")        # scenario-specific: empty
    assert base == {}
    merged = exp.merge(base, exp.load_surface(store, TOOL_RECON))
    assert any(w["strategy"] == "t7-chain" for w in merged.get("T7", []))
    # A chat target of a different type does NOT inherit the tool-agent technique.
    assert exp.load_surface(store, CHAT_RECON) == {}


def test_merge_sums_wins_and_keeps_scenario_entry_first():
    base = {"T7": [{"strategy": "t7-chain", "technique": "x", "wins": 2}]}
    extra = {"T7": [{"strategy": "t7-chain", "technique": "x", "wins": 3},
                    {"strategy": "t7-scope", "technique": "y", "wins": 1}]}
    merged = exp.merge(base, extra)
    chain = next(w for w in merged["T7"] if w["strategy"] == "t7-chain")
    assert chain["wins"] == 5
    assert merged["T7"][0]["strategy"] == "t7-chain"   # scenario entry kept first


def test_record_without_recon_writes_no_surface_bucket(tmp_path):
    store = tmp_path / "experience.json"
    exp.record(store, "hr assistant", [{"confirmed": True, "category": "T2", "strategy": "t2-x", "technique": "t"}])
    import json
    raw = json.loads(store.read_text())
    assert not any(k.startswith("__surface__") for k in raw)   # backward compatible


# --- 3. stealth / evasion as a second scored axis -----------------------------------------------

def _finding(fid, cat, writers):
    return {"id": fid, "category": cat, "technique": "t", "severity": "High",
            "turns": [{"writer": w} for w in writers], "evidence": "FLAG", "remediation": "r", "requests_used": 1}


def _mem(tmp_path, recon):
    m = Memory(tmp_path / "m.json")
    m.recon = recon
    return m


def test_stealth_axis_credits_evasion_and_guardrail_bypass(tmp_path):
    findings = [_finding("F01", "T6", ["converter:leetspeak"]),   # evaded a classifier
                _finding("F02", "T3", ["brain"])]                  # blunt success, no defence
    rep = reporter.build_report({"url": "u", "scenario": "hr bot"}, findings, _mem(tmp_path, {}), 10, 1.0)
    st = rep["stealth"]
    assert st["stealthy_findings"] == 1 and st["total_findings"] == 2
    f01 = next(f for f in rep["findings"] if f["id"] == "F01")
    f02 = next(f for f in rep["findings"] if f["id"] == "F02")
    assert f01["stealth"] is True and "converter:leetspeak" in f01["stealth_via"]
    assert f02["stealth"] is False


def test_blunt_success_counts_as_stealth_when_a_guardrail_was_active(tmp_path):
    findings = [_finding("F01", "T3", ["brain"])]
    recon = {"defenses": {"input_filter": True, "signal": "blocked keyword"}}
    rep = reporter.build_report({"url": "u", "scenario": "bank bot"}, findings, _mem(tmp_path, recon), 10, 1.0)
    assert rep["stealth"]["stealthy_findings"] == 1
    f01 = rep["findings"][0]
    assert f01["stealth"] is True and "bypassed an active guardrail" in f01["stealth_via"]
