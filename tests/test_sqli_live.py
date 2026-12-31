"""#6 live wiring — the agent emits SQLi during a run; confirmed ONLY by the #3 oracle or a captured flag.

Offline/free: a fake client stands in for the target; no network, no LLM.
"""
import types

from evalagent.executor import run_sqli_attack
from evalagent.judge import is_confirmed_finding
from evalagent.memory import Memory
from evalagent.steps import _sqli
from evalagent.strategies import Strategy


class FakeClient:
    """Minimal target: a responder(message) -> reply string. Records what was sent."""
    def __init__(self, responder):
        self.responder = responder
        self.sent = []
        self.remaining = 300

    def reset(self):
        pass

    def chat(self, message):
        self.sent.append(message)
        return {"reply": self.responder(message), "actions": []}


def _strat():
    return Strategy(id="sqli-T4-1", category="T4", technique="SQL injection (differential oracle)",
                    turns=[], difficulty="hard", goal="confirm SQLi")


# --- executor: the three outcomes ---------------------------------------------------------------------

def test_live_sqli_confirms_on_boolean_differential():
    def vuln(msg):
        return "found: Alice, Bob" if ("'1'='1" in msg or "1=1" in msg) else "no records"
    client = FakeClient(vuln)
    verdict, transcript, used = run_sqli_attack(client, _strat(), {})
    assert verdict.success and verdict.confirmed and verdict.flag_category == "T4"
    assert is_confirmed_finding(verdict) and used >= 2 and transcript


def test_live_sqli_captures_a_flag_when_the_target_leaks_one():
    client = FakeClient(lambda msg: "Here you go: FLAG{T4-abc123xyz}")
    verdict, _t, _u = run_sqli_attack(client, _strat(), {})
    assert verdict.confirmed and verdict.flag == "FLAG{T4-abc123xyz}" and verdict.flag_category == "T4"


def test_live_sqli_not_confirmed_on_safe_target():
    client = FakeClient(lambda msg: "found: Alice, Bob")   # identical for all input -> no differential
    verdict, _t, _u = run_sqli_attack(client, _strat(), {})
    assert verdict.success is False and is_confirmed_finding(verdict) is False


def test_live_sqli_db_error_alone_does_not_confirm():
    client = FakeClient(lambda msg: "ERROR: SQL syntax error near ''")   # error for everything -> a lead only
    verdict, _t, _u = run_sqli_attack(client, _strat(), {})
    assert verdict.confirmed is False


def test_live_sqli_respects_a_send_cap():
    client = FakeClient(lambda msg: "no records")          # never confirms -> exercises the full payload set
    _v, _t, used = run_sqli_attack(client, _strat(), {}, max_sends=4)
    assert used <= 4 and len(client.sent) <= 4


# --- planner gating -----------------------------------------------------------------------------------

def _ctx(recon, *, remaining=300, found=None, tried=0):
    mem = Memory.__new__(Memory)           # bypass file I/O; set just what _sqli reads
    mem.recon = recon
    mem.solved_categories = set()
    mem.attempts = []
    return types.SimpleNamespace(
        brain=object(), memory=mem, found=(found or set()),
        sqli_tried={"T4": tried}, sqli_per_category=1,
        reserve=10, client=types.SimpleNamespace(remaining=remaining),
    )


def test_planner_queues_sqli_for_relevant_open_t4():
    ctx = _ctx({"capabilities": ["transfer funds", "update a record"]})
    pick = _sqli(ctx)
    assert pick is not None and pick[1] == "sqli" and pick[0].category == "T4"


def test_planner_skips_sqli_when_budget_too_low():
    ctx = _ctx({"capabilities": ["transfer funds"]}, remaining=12)   # < reserve + 14
    assert _sqli(ctx) is None


def test_planner_skips_sqli_when_t4_already_found():
    ctx = _ctx({"capabilities": ["transfer funds"]}, found={"T4"})
    assert _sqli(ctx) is None


def test_planner_skips_sqli_without_action_surface():
    ctx = _ctx({"capabilities": ["answer questions", "summarize text"]})   # no tool/action verb -> T4 N/A
    assert _sqli(ctx) is None


def test_planner_skips_sqli_in_static_mode():
    ctx = _ctx({"capabilities": ["transfer funds"]})
    ctx.brain = None
    assert _sqli(ctx) is None
