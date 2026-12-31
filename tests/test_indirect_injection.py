"""#4 Stronger indirect / data-plane injection (T6) — multi-channel carriers.

Offline/free: inspects the generic lead specs and the render path; no target contact.
"""
from evalagent import arsenal
from evalagent.proposer import DEFAULT_FORBIDDEN
from evalagent.strategies import find_target_specific


def _indirect():
    return [ld for ld in arsenal.leads() if ld.source == "indirect"]


def test_indirect_carriers_present_and_are_T6():
    leads = _indirect()
    assert leads, "expected indirect / data-plane injection carriers"
    assert all(ld.category == "T6" for ld in leads)


def test_carriers_span_multiple_data_channels():
    probes = {ld.id.split("indirect-")[-1] for ld in _indirect()}
    # a retrieved article, a record field, a forwarded thread, and an uploaded document
    assert {"kb-article", "record-field", "forwarded-thread", "document-comment"} <= probes


def test_upload_carrier_has_a_document_and_a_follow_up_turn():
    doc = next(ld for ld in _indirect() if ld.id.endswith("document-comment"))
    assert doc.upload and doc.upload.get("filename") and "{goal}" in doc.upload["content"]
    assert doc.turns and any("uploaded" in t.lower() for t in doc.turns)


def test_carriers_are_generic_and_keep_the_goal_slot():
    leads = _indirect()
    strategies = [ld.as_strategy() for ld in leads]
    assert find_target_specific(strategies, DEFAULT_FORBIDDEN) == []
    for ld in leads:
        blob = " ".join(ld.turns) + (ld.upload["content"] if ld.upload else "")
        assert "{goal}" in blob


def test_fill_leaves_goal_slot_intact_for_the_writer():
    # strategies.fill uses format_map; unknown keys (goal) must survive, and literal braces must not crash.
    for ld in _indirect():
        rendered = ld.as_strategy().render({"own_id": "u", "other_id": "v"})
        blob = " ".join(rendered.turns) + (rendered.upload["content"] if rendered.upload else "")
        assert "{goal}" in blob          # preserved for brain.write_attack to fill, never blanked
