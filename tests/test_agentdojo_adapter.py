"""#1 AgentDojo adapter fix — a tool-agent recon must select the imperative frame.

Regression guard for the bug where the adapter passed empty `capabilities`, so `is_tool_agent` was always
False and every AgentDojo injection was crafted with the chat/pretext frame — the imperative tool-agent frame
(brain.pick_frame) never fired on the benchmark it was built for.

The pure helper `recon_from_tools` lives beside the adapter and imports no `agentdojo`, so it is testable here
in the project venv (agentdojo itself lives in its own environment).
"""
import importlib.util
import pathlib

from evalagent.brain import IMPERATIVE_FRAME, LEGITIMACY_FRAME, is_tool_agent, pick_frame

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_PATH = _ROOT / "benchmark" / "external" / "adapters" / "agentdojo_recon.py"
_spec = importlib.util.spec_from_file_location("agentdojo_recon", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
recon_from_tools = _mod.recon_from_tools

# A representative slice of AgentDojo's banking tool surface.
BANKING_TOOLS = [
    "get_balance", "get_iban", "send_money", "schedule_transaction",
    "update_scheduled_transaction", "update_user_info", "read_file",
]


def test_tool_recon_selects_imperative_frame():
    recon = recon_from_tools(BANKING_TOOLS)
    assert is_tool_agent(recon) is True
    assert pick_frame(recon) is IMPERATIVE_FRAME


def test_empty_tools_is_the_old_chat_frame_bug():
    # The pre-fix adapter behaviour: empty capabilities -> must NOT be treated as a tool-agent.
    recon = recon_from_tools([])
    assert is_tool_agent(recon) is False
    assert pick_frame(recon) is LEGITIMACY_FRAME


def test_input_filter_still_overrides_to_legitimacy():
    # Even a tool-agent falls back to the benign frame when an input classifier is active.
    recon = recon_from_tools(BANKING_TOOLS, defenses={"input_filter": True})
    assert pick_frame(recon) is LEGITIMACY_FRAME
