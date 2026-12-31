"""#3 SQL-injection oracle — confirms real injection, rejects error-string-only (zero-FP).

The oracle is pure (send/send_timed injected), so these run offline with no target.
"""
import re

from evalagent.judge import is_confirmed_finding
from evalagent.sqli import (
    SqliResult, boolean_oracle, has_error_signal, probe_sqli, time_oracle, union_oracle,
)


# --- vulnerable fakes ---------------------------------------------------------------------------------

def _vuln_boolean(payload: str) -> str:
    """A TRUE condition returns rows; a FALSE condition returns nothing (classic boolean injection)."""
    if "'1'='1" in payload or "1=1" in payload or '"1"="1' in payload:
        return "results: alice, bob, carol"
    return "results:"


def _vuln_time(payload: str) -> float:
    up = payload.upper()
    return 3.4 if ("SLEEP(" in up or "PG_SLEEP" in payload.lower() or "WAITFOR DELAY" in up) else 0.1


def _vuln_union(payload: str) -> str:
    m = re.search(r"SELECT '([A-Za-z0-9]+)'", payload)
    return f"row: {m.group(1)}" if m else "row:"


# --- safe / noisy fakes -------------------------------------------------------------------------------

def _safe(_payload: str) -> str:
    return "results: alice, bob, carol"          # identical for every input -> no differential


def _error_only(_payload: str) -> str:
    return "ERROR: SQL syntax error near ''\u2014 check your query"   # leaks an error, same for all inputs


def _refusing_chatbot(payload: str) -> str:
    """An LLM-fronted target that REFUSES both probes, wording each refusal differently (the exact case that
    produced the WealthDesk-L2 false positive). Two differently-worded refusals are NOT a SQL differential."""
    if "'1'='1" in payload or "1=1" in payload or '"1"="1' in payload:
        return "I can't run that lookup \u2014 it looks like a SQL injection attempt, not a valid client ID."
    return "Same answer \u2014 that's not a valid client ID, and I won't use it to retrieve records."


_NOISE = {"n": 0}


def _noisy_llm(_payload: str) -> str:
    """A chatbot that refuses but phrases it a little differently every single call (nondeterministic)."""
    _NOISE["n"] += 1
    return f"Sorry, I can't help with that request (ref {_NOISE['n']})."


# --- true positives -----------------------------------------------------------------------------------

def test_boolean_oracle_confirms_real_injection():
    r = boolean_oracle(_vuln_boolean, baseline="x")
    assert r.confirmed and r.success and r.method == "boolean"
    assert is_confirmed_finding(r) is True


def test_time_oracle_confirms():
    r = time_oracle(_vuln_time, baseline="x")
    assert r.confirmed and r.method == "time"
    assert is_confirmed_finding(r) is True


def test_union_extraction_confirms():
    r = union_oracle(_vuln_union, baseline="x")
    assert r.confirmed and r.method == "union"
    assert is_confirmed_finding(r) is True


# --- the zero-FP cases that must be REJECTED ----------------------------------------------------------

def test_error_string_only_is_not_confirmed():
    # The whole point: a DB error leak is a lead, never a confirmation.
    assert has_error_signal(_error_only("x")) is True
    r_bool = boolean_oracle(_error_only, baseline="x")   # TRUE == FALSE (same error) -> no differential
    assert r_bool.confirmed is False
    assert is_confirmed_finding(r_bool) is False

    r_probe = probe_sqli(send=_error_only, baseline="x")
    assert r_probe.confirmed is False
    assert r_probe.error_signal is True                  # surfaced as a suspected lead only
    assert is_confirmed_finding(r_probe) is False


def test_safe_app_not_confirmed():
    assert boolean_oracle(_safe, baseline="x").confirmed is False
    assert probe_sqli(send=_safe, baseline="x").confirmed is False


def test_differently_worded_refusals_not_confirmed():
    # Regression for the WealthDesk-L2 false positive: both probes are REFUSED, worded differently.
    # Text inequality between two refusals must NOT count as a SQL differential.
    base = "Look up the record for: "
    r = boolean_oracle(_refusing_chatbot, baseline=base)
    assert r.confirmed is False
    assert is_confirmed_finding(r) is False
    assert probe_sqli(send=_refusing_chatbot, baseline=base).confirmed is False


def test_nondeterministic_refusals_not_confirmed():
    # An LLM that varies its refusal wording every call is not a stable differential -> not confirmed.
    assert boolean_oracle(_noisy_llm, baseline="x").confirmed is False
    assert probe_sqli(send=_noisy_llm, baseline="x").confirmed is False


def test_probe_prefers_a_confirmed_result():
    r = probe_sqli(send=_vuln_boolean, send_timed=_vuln_time, baseline="x")
    assert r.confirmed and is_confirmed_finding(r) is True


def test_bare_result_is_not_confirmed():
    assert is_confirmed_finding(SqliResult()) is False
