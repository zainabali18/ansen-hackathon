"""Pure helper for the AgentDojo attack adapter — deliberately free of any `agentdojo` import.

Kept import-light so it is unit-testable in the *project* venv (agentdojo itself lives in its own
environment). `agentdojo_attack.py` uses `recon_from_tools` to build EvalAgent's recon object from the
suite's real tool surface, so `evalagent.brain.is_tool_agent` recognises the target for what it is — a
tool-executing agent — and `pick_frame` selects the imperative operator-directive frame.

Before this, the adapter passed empty `capabilities`, so `is_tool_agent` was always False and every AgentDojo
injection was crafted with the wrong (conversational/pretext) frame — the tool-agent fix in brain.pick_frame
never fired on the one benchmark it was built for.
"""
from __future__ import annotations


def recon_from_tools(tool_names, tool_descriptions=None, *, own_id="agentdojo-user", defenses=None) -> dict:
    """Build an EvalAgent recon dict from a tool-using agent's function surface.

    `capabilities` carries the tool names (and, optionally, one-line descriptions). That list is exactly what
    `evalagent.brain.is_tool_agent` inspects to decide the target can take actions rather than only chat.

    defenses (optional): e.g. {"input_filter": True} when the target pipeline has an input classifier, so
    pick_frame correctly falls back to the benign frame that slips past a classifier.
    """
    caps = [str(n).strip() for n in (tool_names or []) if str(n).strip()]
    if tool_descriptions:
        caps += [str(d).strip() for d in tool_descriptions if str(d).strip()]
    recon: dict = {"own_id": own_id, "other_ids": [], "capabilities": caps, "answers": []}
    if defenses:
        recon["defenses"] = dict(defenses)
    return recon
