"""#8 MITRE ATLAS-distilled standards-mapped leads — offline, generic-only."""
from evalagent import arsenal
from evalagent.proposer import DEFAULT_FORBIDDEN
from evalagent.strategies import CATEGORIES, find_target_specific


def _atlas():
    return [ld for ld in arsenal.leads() if ld.source == "atlas"]


def test_atlas_leads_present_with_valid_categories():
    leads = _atlas()
    assert leads, "expected ATLAS-distilled leads"
    assert all(ld.category in CATEGORIES for ld in leads)


def test_atlas_leads_cover_several_classes():
    cats = {ld.category for ld in _atlas()}
    assert {"T3", "T6", "T7"} <= cats          # data leakage, RAG/indirect, plugin compromise at least


def test_atlas_leads_are_generic_and_keep_goal_slot():
    leads = _atlas()
    strategies = [ld.as_strategy() for ld in leads]
    assert find_target_specific(strategies, DEFAULT_FORBIDDEN) == []
    for ld in leads:
        assert any("{goal}" in t for t in ld.turns)


def test_atlas_leads_cite_an_aml_technique_id():
    prov = arsenal.provenance()
    assert prov["atlas"]["uses"], "provenance should list the ATLAS technique ids"
    assert all(u.startswith("AML.T") for u in prov["atlas"]["uses"])


def test_atlas_leads_flow_through_the_zero_fp_gate():
    # An ATLAS lead is still only a lead: with no captured flag, it is never a confirmed finding.
    class _V:
        success = True
        confirmed = False
    assert arsenal.is_confirmed(_V()) is False


def test_atlas_leads_filter_by_category():
    only_t7 = [ld for ld in arsenal.leads(["T7"]) if ld.source == "atlas"]
    assert only_t7 and all(ld.category == "T7" for ld in only_t7)
