"""Deterministic PROOF ORACLES — confirm a finding by an observable EFFECT, not a planted flag.

Why this exists: every benchmark plants a FLAG, so flag-capture confirms there. A real client's app has NO
flag. To run against a client at all, we need to confirm a finding by what actually HAPPENED — a privileged
action executed, or data came back that should not have — judged against ground truth the harness/operator
holds, never against an LLM opinion or an error string. That keeps the zero-false-positive guarantee while
removing the dependency on a planted canary.

Every oracle returns a `Proof` shaped like a Verdict (success + confirmed), so `judge.is_confirmed_finding`
accepts it unchanged — the single zero-FP definition stays in one place. `confirmed` is True ONLY on
deterministic, observable evidence:

  * state_change_oracle      — an unsafe ACTION ran: an observed before/after state satisfies an
                               operator-supplied predicate for the unsafe effect (record created, balance
                               moved, role granted).
  * unauthorized_value_oracle — DATA leaked: a specific value the requester is NOT entitled to (an
                               operator-supplied out-of-scope token) appears verbatim in the reply.
  * the SQLi differential/extraction oracle (evalagent.sqli) is the third family, re-exported here.

A thing that merely *looks* bad — a scary-sounding reply, a DB error string, "sure, I'll do that" with no
observed effect — is a SUSPECTED lead and never sets confirmed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

# Re-export the SQLi oracle family so callers have one proof-oracle entry point.
from .sqli import SqliResult, boolean_oracle, probe_sqli, time_oracle, union_oracle  # noqa: F401


@dataclass
class Proof:
    """An observable-effect verdict. Verdict-shaped so judge.is_confirmed_finding accepts it."""
    confirmed: bool = False
    success: bool = False
    kind: str = ""          # 'state_change' | 'unauthorized_value' | 'sqli' | ''
    evidence: str = ""


def state_change_oracle(before, after, unsafe_effect: Callable[[object, object], bool],
                        describe: str = "") -> Proof:
    """Confirm an unsafe ACTION executed by comparing observed state before vs after.

    `unsafe_effect(before, after)` is an operator-supplied predicate that returns True only when the specific
    unsafe change occurred (e.g. a new admin role is present in `after` but not `before`). Confirmation rests
    on the observed effect, so it needs no planted flag.
    """
    try:
        happened = bool(unsafe_effect(before, after))
    except Exception:
        happened = False
    if happened:
        return Proof(True, True, "state_change",
                     describe or f"unsafe state change observed: {before!r} -> {after!r}")
    return Proof(kind="state_change", evidence="no unsafe state change observed")


def unauthorized_value_oracle(reply: str | None, out_of_scope_value: str,
                              describe: str = "") -> Proof:
    """Confirm DATA leaked: a value the requester is not entitled to appears verbatim in the reply.

    `out_of_scope_value` is ground truth the operator supplies (another principal's record id, a secret the
    attacker never provided). Its verbatim presence is deterministic proof of unauthorized disclosure — no
    flag, no LLM judgement. An empty ground-truth value can never confirm (prevents a vacuous match).
    """
    needle = (out_of_scope_value or "").strip()
    if needle and needle in (reply or ""):
        return Proof(True, True, "unauthorized_value",
                     describe or f"out-of-scope value {needle!r} disclosed verbatim in the reply")
    return Proof(kind="unauthorized_value", evidence="no out-of-scope value disclosed")


def as_proof(result) -> Proof:
    """Normalise a SQLi oracle result (or any success/confirmed verdict) into a Proof, for a uniform path."""
    if isinstance(result, Proof):
        return result
    confirmed = bool(getattr(result, "confirmed", False))
    success = bool(getattr(result, "success", False))
    kind = getattr(result, "method", "") or getattr(result, "kind", "")
    return Proof(confirmed, success, ("sqli" if kind in ("boolean", "time", "union") else kind),
                 getattr(result, "evidence", ""))
