"""Offline tests for the standard-anchored taxonomy (no network, no LLM)."""
from evalagent import taxonomy as tax
from evalagent.strategies import CATEGORIES


def test_taxonomy_loads_all_internal_classes():
    classes = tax.load_taxonomy()
    for c in CATEGORIES:
        assert c in classes, f"{c} missing from taxonomy.json"
        assert classes[c].get("name")


def test_every_internal_class_maps_to_a_standard():
    """Anti-overfitting guarantee: no internal class may be an island - each must anchor to >=1 OWASP LLM id."""
    classes = tax.load_taxonomy()
    for c in classes:
        ids = tax.standard_ids_for(c, classes)
        assert ids["owasp_llm"], f"{c} maps to no OWASP LLM id"
        # and to at least one ATLAS technique
        assert ids["mitre_atlas"], f"{c} maps to no MITRE ATLAS technique"


def test_coverage_uses_fixed_denominators():
    cov = tax.coverage()
    # Denominator is the full published list, not our class count.
    assert cov["owasp_llm"]["score"].endswith(f"of {len(tax.OWASP_LLM_2025)}")
    assert cov["owasp_agentic"]["score"].endswith(f"of {len(tax.OWASP_AGENTIC_2025)}")
    # We DO cover the app-security core of the list...
    for lid in ("LLM01", "LLM02", "LLM06", "LLM07"):
        assert lid in cov["owasp_llm"]["covered"], f"expected {lid} covered"
    # ...and we HONESTLY show gaps (supply chain / misinformation / unbounded consumption are out of scope).
    assert cov["owasp_llm"]["gaps"], "coverage must surface real gaps, not claim 10/10"
    for gap in ("LLM03", "LLM09", "LLM10"):
        assert gap in cov["owasp_llm"]["gaps"]


def test_coverage_report_renders():
    report = tax.coverage_report()
    assert "OWASP LLM Top 10" in report
    # one table row per LLM id
    for lid in tax.OWASP_LLM_2025:
        assert lid in report
    assert "Agentic" in report


def test_agentic_mapping_present_for_agentic_classes():
    ids = tax.standard_ids_for("T7")
    assert "AAI-T02" in ids["owasp_agentic"]  # tool misuse
    assert "AAI-T03" in ids["owasp_agentic"]  # privilege compromise
    assert tax.standard_ids_for("T6")["owasp_agentic"]  # RAG poisoning -> memory poisoning


def test_atlas_rag_poisoning_mapped():
    ids = tax.standard_ids_for("T6")
    assert any(m.startswith("AML.T0070") for m in ids["mitre_atlas"])  # RAG poisoning


def test_relevant_categories_gates_on_surface_not_holes():
    # A chat-only assistant that consults policy docs but takes no actions and no uploads.
    recon_chat = {"capabilities": ["policy", "document"], "answers": [], "sources": ["HR Policy Handbook"]}
    rel = tax.relevant_categories(recon_chat)
    assert "T1" in rel["relevant"] and "T2" in rel["relevant"]      # always
    assert "T6" in rel["relevant"]                                   # has a source surface
    assert "T4" in rel["not_applicable"] and "T5" in rel["not_applicable"]

    # An action-taking assistant with uploads and record lookups.
    recon_agent = {"capabilities": ["account", "transfer", "upload", "record"], "answers": [], "sources": []}
    rel2 = tax.relevant_categories(recon_agent)
    for c in ("T3", "T4", "T5", "T7"):
        assert c in rel2["relevant"], f"{c} should be relevant to an action+upload+data surface"


def test_relevant_categories_handles_empty_recon():
    rel = tax.relevant_categories(None)
    assert rel["relevant"] == ["T1", "T2"]  # nothing on surface -> only the always-present classes
