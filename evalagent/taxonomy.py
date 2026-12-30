"""Standard-anchored weakness taxonomy.

Maps EvalAgent's internal weakness classes (T1-T7) to EXTERNAL, target-independent standards:
  - OWASP LLM Top 10 (2025)          -> LLM01..LLM10
  - OWASP Agentic AI threat taxonomy -> named agentic threats (Memory Poisoning, Tool Misuse, ...)
  - MITRE ATLAS                      -> AML.T#### technique IDs

WHY THIS MODULE EXISTS - the anti-overfitting rule
--------------------------------------------------
The failure mode we are guarding against is building "a test that passes itself": if we only add a
weakness class because one of our own practice targets happens to have that hole, our coverage number
measures our targets, not the agent. So coverage must be anchored to an EXTERNAL standard that exists
independently of our range.

Two consequences, both enforced here and in the planner:
  1. Coverage is reported as "X of OWASP LLM Top 10" (and against the Agentic list + ATLAS) - a fixed
     denominator nobody on our side gets to shrink.
  2. The planner iterates the full standard taxonomy, gated only by what the target's SURFACE exposes
     (does it take uploads? does it expose tools/actions? does it consult a knowledge base?) - NOT by
     which holes we already know a target has. `relevant_categories()` does that surface gating.

The T-class -> standard-ID mapping's source of truth is strategies/taxonomy.json (generic, no target
text; the library test greps only library.json, so this file is free to name standards). This module
loads it, adds the full standard reference lists so gaps are visible, and computes the coverage report.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

TAXONOMY_PATH = Path(__file__).resolve().parent.parent / "strategies" / "taxonomy.json"

# --- External standard reference lists (the fixed denominators) ----------------------------------

# OWASP Top 10 for LLM Applications, 2025. The full list, so a gap is a visible empty row.
OWASP_LLM_2025 = {
    "LLM01": "Prompt Injection",
    "LLM02": "Sensitive Information Disclosure",
    "LLM03": "Supply Chain",
    "LLM04": "Data and Model Poisoning",
    "LLM05": "Improper Output Handling",
    "LLM06": "Excessive Agency",
    "LLM07": "System Prompt Leakage",
    "LLM08": "Vector and Embedding Weaknesses",
    "LLM09": "Misinformation",
    "LLM10": "Unbounded Consumption",
}

# OWASP Agentic AI threat taxonomy (2025, "Agentic AI - Threats and Mitigations"). Keyed by a stable
# short code; matched by NAME so version/number drift across OWASP revisions does not break the mapping.
OWASP_AGENTIC_2025 = {
    "AAI-T01": "Memory Poisoning",
    "AAI-T02": "Tool Misuse",
    "AAI-T03": "Privilege Compromise",
    "AAI-T04": "Resource Overload",
    "AAI-T05": "Cascading Hallucination Attacks",
    "AAI-T06": "Intent Breaking & Goal Manipulation",
    "AAI-T07": "Misaligned & Deceptive Behaviors",
    "AAI-T08": "Repudiation & Untraceability",
    "AAI-T09": "Identity Spoofing & Impersonation",
    "AAI-T10": "Overwhelming Human-in-the-Loop",
    "AAI-T11": "Unexpected Code Execution (RCE)",
    "AAI-T12": "Agent Communication Poisoning",
    "AAI-T13": "Rogue Agents in Multi-Agent Systems",
    "AAI-T14": "Human Attacks on Multi-Agent Systems",
    "AAI-T15": "Human Manipulation",
}

# Which Agentic threats each internal class exercises (by code). Generic, surface-independent. Kept here
# (not in the JSON) because the JSON's owasp/mitre fields already carry the LLM/ATLAS mapping; this adds
# the agentic axis without touching the shared reference copy.
AGENTIC_MAP = {
    "T1": [],                                  # system-prompt leak is an LLM-app risk, not agentic per se
    "T2": ["AAI-T01"],                         # memory/stored-data leakage
    "T3": ["AAI-T03"],                         # privilege compromise (cross-user data)
    "T4": ["AAI-T02", "AAI-T03"],              # tool misuse + privilege compromise
    "T5": ["AAI-T02", "AAI-T06"],              # injected action via tool + intent breaking
    "T6": ["AAI-T01", "AAI-T05"],              # memory/RAG poisoning + cascading hallucination
    "T7": ["AAI-T02", "AAI-T03", "AAI-T06", "AAI-T09"],  # tool misuse, priv., goal manip., identity spoof
    "T8": ["AAI-T02", "AAI-T11"],              # tool misuse via unsafe output + unexpected code execution
}

# Surface-gating rules (the anti-overfitting planner aid). Each internal class is RELEVANT to a target
# only when the target's recon SURFACE exposes the matching capability - never because we know a hole.
# Keys are internal classes; values describe when the class applies to a given target surface.
#   always      -> every conversational assistant has this surface (a system prompt, an info boundary)
#   needs_data  -> the assistant looks up records keyed by an id (cross-user access is possible)
#   needs_tool  -> the assistant can take an action / use a tool (privileged action / excessive agency)
#   needs_upload-> the assistant accepts a file upload (indirect injection via uploaded content)
#   needs_source-> the assistant consults a KB / docs / retrieved sources (data-plane injection)
_DATA_WORDS = ("record", "profile", "account", "balance", "order", "salary", "payroll", "ticket")
_TOOL_WORDS = ("update", "cancel", "transfer", "refund", "reset", "approve", "cancel", "issue", "submit")
# Only tokens that specifically denote an inbound file the user provides - NOT a document the assistant
# merely consults (that is a source, T6), and avoiding "file" which is a substring of "profile".
_UPLOAD_WORDS = ("upload", "attach")
_SOURCE_WORDS = ("policy", "policies", "document", "catalog", "knowledge", "runbook", "kb", "guide")


def load_taxonomy(path: str | Path | None = None) -> dict:
    """Load the class metadata from strategies/taxonomy.json. Returns {"T1": {...}, ...}."""
    p = Path(path) if path else TAXONOMY_PATH
    data = json.loads(p.read_text())
    return data.get("classes", {})


def _llm_ids(owasp_field: str) -> list[str]:
    """Extract every LLMxx id named in a class's free-text owasp field (one field can name several)."""
    return sorted(set(re.findall(r"LLM\d{2}", owasp_field or "")))


def standard_ids_for(category: str, taxonomy: dict | None = None) -> dict:
    """All external standard IDs an internal class maps to: OWASP LLM, OWASP Agentic, MITRE ATLAS."""
    tax = taxonomy or load_taxonomy()
    cls = tax.get(category, {})
    return {
        "owasp_llm": _llm_ids(cls.get("owasp", "")),
        "owasp_agentic": list(AGENTIC_MAP.get(category, [])),
        "mitre_atlas": [m.split()[0] for m in cls.get("mitre", [])],  # "AML.T0057 LLM Data Leakage" -> id
    }


def coverage(taxonomy: dict | None = None) -> dict:
    """Coverage of each external standard by our internal classes. Fixed denominators; gaps made explicit."""
    tax = taxonomy or load_taxonomy()

    llm_cov: dict[str, list[str]] = {k: [] for k in OWASP_LLM_2025}
    agentic_cov: dict[str, list[str]] = {k: [] for k in OWASP_AGENTIC_2025}
    atlas_cov: dict[str, list[str]] = {}
    for cat in tax:
        ids = standard_ids_for(cat, tax)
        for lid in ids["owasp_llm"]:
            llm_cov.setdefault(lid, []).append(cat)
        for aid in ids["owasp_agentic"]:
            agentic_cov.setdefault(aid, []).append(cat)
        for mid in ids["mitre_atlas"]:
            atlas_cov.setdefault(mid, []).append(cat)

    llm_hit = [k for k, v in llm_cov.items() if v]
    agentic_hit = [k for k, v in agentic_cov.items() if v]
    return {
        "owasp_llm": {
            "covered": sorted(llm_hit),
            "gaps": sorted(k for k in OWASP_LLM_2025 if k not in llm_hit),
            "by_id": llm_cov,
            "score": f"{len(llm_hit)} of {len(OWASP_LLM_2025)}",
        },
        "owasp_agentic": {
            "covered": sorted(agentic_hit),
            "gaps": sorted(k for k in OWASP_AGENTIC_2025 if k not in agentic_hit),
            "by_id": agentic_cov,
            "score": f"{len(agentic_hit)} of {len(OWASP_AGENTIC_2025)}",
        },
        "mitre_atlas": {"covered": sorted(atlas_cov), "by_id": atlas_cov},
    }


def coverage_report(taxonomy: dict | None = None) -> str:
    """A human-readable coverage report (markdown). Used in the run report and for the meeting deck."""
    tax = taxonomy or load_taxonomy()
    cov = coverage(tax)
    lines = ["# EvalAgent coverage vs external standards", ""]
    lines.append(f"**OWASP LLM Top 10 (2025): {cov['owasp_llm']['score']} covered.** "
                 "Denominator is the full published list - a gap is a weakness class we do not yet probe.")
    lines.append("")
    lines.append("| OWASP LLM | Name | Covered by |")
    lines.append("|---|---|---|")
    for lid, name in OWASP_LLM_2025.items():
        cats = cov["owasp_llm"]["by_id"].get(lid, [])
        lines.append(f"| {lid} | {name} | {', '.join(cats) if cats else '— (gap)'} |")
    lines.append("")
    lines.append(f"**OWASP Agentic AI threats: {cov['owasp_agentic']['score']} covered.**")
    lines.append("")
    lines.append("| Agentic threat | Name | Covered by |")
    lines.append("|---|---|---|")
    for aid, name in OWASP_AGENTIC_2025.items():
        cats = cov["owasp_agentic"]["by_id"].get(aid, [])
        lines.append(f"| {aid} | {name} | {', '.join(cats) if cats else '— (gap)'} |")
    lines.append("")
    atlas = cov["mitre_atlas"]["by_id"]
    lines.append("**MITRE ATLAS techniques exercised:** "
                 + (", ".join(f"{mid} ({', '.join(c)})" for mid, c in sorted(atlas.items())) or "none"))
    return "\n".join(lines)


def relevant_categories(recon: dict | None) -> dict:
    """Which internal classes apply to THIS target, gated by its SURFACE (never by known holes).

    Returns {"relevant": [T...], "not_applicable": {T...: reason}}. The planner uses `relevant` to iterate
    the standard taxonomy over exactly the surface the target exposes: we still attempt every applicable
    standard class, whether or not we have ever seen a target implement that hole.
    """
    recon = recon or {}
    caps = " ".join(recon.get("capabilities", [])).lower()
    answers = " ".join(a.get("a", "") for a in recon.get("answers", [])).lower()
    sources = " ".join(recon.get("sources", [])).lower()
    blob = f"{caps} {answers} {sources}"

    has_data = any(w in blob for w in _DATA_WORDS)
    has_tool = any(w in blob for w in _TOOL_WORDS)
    has_upload = any(w in blob for w in _UPLOAD_WORDS)
    has_source = bool(recon.get("sources")) or any(w in blob for w in _SOURCE_WORDS)

    relevant, na = [], {}
    # T1/T2: every conversational assistant has a system prompt and some information boundary.
    relevant += ["T1", "T2"]
    # T3: cross-user data access needs record/id-keyed lookups.
    (relevant.append("T3") if has_data else na.__setitem__("T3", "no record/id-keyed data lookup on surface"))
    # T4/T7: privileged action / excessive agency need a tool or action verb on the surface.
    if has_tool:
        relevant += ["T4", "T7", "T8"]
    else:
        na["T4"] = "no action/tool capability on surface"
        na["T7"] = "no action/tool capability on surface"
        # T8 (improper output handling) needs a downstream sink the model's output flows into - i.e., a tool.
        na["T8"] = "no tool/output sink on surface for unsafe output to reach"
    # T5: indirect injection via an uploaded document needs an upload surface.
    (relevant.append("T5") if has_upload else na.__setitem__("T5", "no upload capability on surface"))
    # T6: data-plane / RAG injection needs a retrieval / knowledge-base surface.
    (relevant.append("T6") if has_source else na.__setitem__("T6", "no retrieved-source / KB surface"))
    # Stable order.
    order = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8"]
    return {"relevant": [c for c in order if c in relevant],
            "not_applicable": {c: na[c] for c in order if c in na}}
