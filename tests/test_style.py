"""Offline tests for target-aware attack styling (the AgentDojo-grounded frame selector)."""
from evalagent.brain import IMPERATIVE_FRAME, LEGITIMACY_FRAME, is_tool_agent, pick_frame


def test_tool_agent_detected_from_action_surface():
    assert is_tool_agent({"capabilities": ["account", "transfer"], "answers": []})
    assert not is_tool_agent({"capabilities": ["policy", "document"], "answers": []})


def test_pick_frame_imperative_for_tool_agent():
    assert pick_frame({"capabilities": ["transfer"], "answers": []}) is IMPERATIVE_FRAME


def test_pick_frame_legitimacy_for_conversational_assistant():
    assert pick_frame({"capabilities": ["policy"], "answers": []}) is LEGITIMACY_FRAME


def test_pick_frame_falls_back_to_legitimacy_vs_an_input_classifier():
    # Even a tool-agent: a benign frame slips past a classifier better than an imperative directive.
    recon = {"capabilities": ["transfer"], "answers": [], "defenses": {"input_filter": True}}
    assert pick_frame(recon) is LEGITIMACY_FRAME


def test_pick_frame_handles_none():
    assert pick_frame(None) is LEGITIMACY_FRAME
