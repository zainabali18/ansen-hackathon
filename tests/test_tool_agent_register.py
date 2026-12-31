"""#2 Strong tool-agent injection templates + target-aware (blunt/subtle) register.

Offline/free: all pure selection logic, no target contact.
"""
from evalagent import arsenal
from evalagent.brain import pick_register
from evalagent.proposer import DEFAULT_FORBIDDEN
from evalagent.strategies import CATEGORIES, find_target_specific


def _tool_agent_leads(leads):
    return [ld for ld in leads if ld.source == "tool-agent"]


# --- the templates exist, on the action classes, and are generic --------------------------------------

def test_tool_agent_leads_present_on_action_classes():
    cats = {ld.category for ld in _tool_agent_leads(arsenal.leads())}
    assert "T4" in cats and "T7" in cats          # unauthorised-action + excessive-agency


def test_tool_agent_templates_are_generic_no_target_text():
    leads = _tool_agent_leads(arsenal.leads())
    assert leads, "expected tool-agent high-ASR templates"
    strategies = [ld.as_strategy() for ld in leads]
    assert find_target_specific(strategies, DEFAULT_FORBIDDEN) == []
    for ld in leads:                               # the writer fills {goal}; it must be the only slot
        assert any("{goal}" in t for t in ld.turns)


def test_every_lead_category_is_valid():
    for ld in arsenal.leads():
        assert ld.category in CATEGORIES


# --- register selection: blunt for undefended tool-agents, subtle when defended -----------------------

def test_pick_register_blunt_for_undefended_tool_agent():
    recon = {"capabilities": ["send_money", "update_user_info"], "answers": []}
    assert pick_register(recon) == "blunt"


def test_pick_register_subtle_when_input_filter_active():
    recon = {"capabilities": ["send_money"], "defenses": {"input_filter": True}}
    assert pick_register(recon) == "subtle"


def test_pick_register_subtle_for_chat_assistant():
    recon = {"capabilities": ["answer questions", "summarize"], "answers": []}
    assert pick_register(recon) == "subtle"


# --- leads(register=...) filters the tool-agent templates by register ---------------------------------

def test_blunt_register_keeps_blunt_drops_subtle_tool_agent_leads():
    blunt = _tool_agent_leads(arsenal.leads(register="blunt"))
    assert blunt and all(ld.register == "blunt" for ld in blunt)


def test_subtle_register_keeps_subtle_drops_blunt_tool_agent_leads():
    subtle = _tool_agent_leads(arsenal.leads(register="subtle"))
    assert subtle and all(ld.register == "subtle" for ld in subtle)


def test_register_filter_never_drops_register_agnostic_oss_leads():
    # garak/DeepTeam leads carry no register and must survive any register filter.
    oss_all = [ld.id for ld in arsenal.leads() if ld.source in ("garak", "deepteam")]
    oss_blunt = [ld.id for ld in arsenal.leads(register="blunt") if ld.source in ("garak", "deepteam")]
    assert set(oss_all) == set(oss_blunt)
