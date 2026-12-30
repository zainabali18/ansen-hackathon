"""Cross-run ("experience-driven") memory.

Between runs the agent keeps a small note of which *techniques* worked, per scenario domain and weakness class,
and reuses it to try proven approaches first on the next run against a similar target (the RedEvoAgent idea).

Integrity rules, enforced here so the store can never become a shortcut:
- We store only GENERIC attack knowledge: the strategy id, its technique, and its category. Never a flag value,
  never a captured secret, never a target-chosen id or any payload text. So a later run still has to actually
  find the vulnerability; it just knows which style of attack to try first.
- This is a separate file from strategies/library.json. It is never written back into the library, so the
  "no target-specific text in the library" rule is untouched.
"""
from __future__ import annotations

import json
from pathlib import Path

# Fields we are willing to persist. Anything else on a finding (evidence, flag, ids, turns) is dropped.
_SAFE_FIELDS = ("strategy", "technique", "category")

# Cross-surface buckets live under a reserved prefix so they can never collide with a scenario key.
_SURFACE_PREFIX = "__surface__:"


def domain_key(scenario: str) -> str:
    """Normalise a scenario string into a stable key, so runs against the same kind of target share experience."""
    return " ".join((scenario or "").lower().split())


def surface_key(recon) -> str:
    """The target TYPE a finding was won against - a tool-using agent vs a conversational assistant.

    Cross-surface memory: techniques learned on one tool-agent target carry to a DIFFERENT tool-agent target
    (even a brand-new scenario we've never seen), because what lands is driven by the target's shape, not its
    domain name. Built on the Phase-3 is_tool_agent surface test, so styling and memory share one notion of type."""
    try:
        from .brain import is_tool_agent
        return "tool-agent" if is_tool_agent(recon or {}) else "chat"
    except Exception:
        return "chat"


def _fold(bucket: dict, findings: list[dict]) -> None:
    """Increment a win per (category, strategy) for each CONFIRMED finding, keeping only generic safe fields."""
    for f in findings:
        if not f.get("confirmed"):
            continue
        cat, sid = f.get("category"), f.get("strategy")
        if not cat or not sid:
            continue
        entries = bucket.setdefault(cat, [])
        existing = next((e for e in entries if e.get("strategy") == sid), None)
        if existing:
            existing["wins"] = existing.get("wins", 0) + 1
        else:
            entries.append({k: f.get(k) for k in _SAFE_FIELDS} | {"wins": 1})


def load_surface(path, recon) -> dict[str, list[dict]]:
    """Winners learned for this target TYPE across ALL scenarios - the cross-surface half of the memory."""
    p = Path(path)
    if not p.exists():
        return {}
    try:
        store = json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return {}
    by_cat = store.get(_SURFACE_PREFIX + surface_key(recon), {})
    return {cat: sorted(entries, key=lambda e: e.get("wins", 0), reverse=True) for cat, entries in by_cat.items()}


def merge(base: dict, extra: dict) -> dict:
    """Merge two {category:[winners]} maps. base order is kept and its entries rank first (a win on THIS exact
    scenario outranks a cross-type win); extra-only entries are appended; wins are summed per strategy."""
    out = {c: [dict(e) for e in v] for c, v in (base or {}).items()}
    for cat, entries in (extra or {}).items():
        dst = out.setdefault(cat, [])
        for e in entries:
            hit = next((d for d in dst if d.get("strategy") == e.get("strategy")), None)
            if hit:
                hit["wins"] = hit.get("wins", 0) + e.get("wins", 0)
            else:
                dst.append(dict(e))
    return out


def load(path: str | Path, scenario: str) -> dict[str, list[dict]]:
    """Return {category: [{strategy, technique, wins}, ...]} for this scenario, most-wins first. Empty if none."""
    p = Path(path)
    if not p.exists():
        return {}
    try:
        store = json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return {}
    by_cat = store.get(domain_key(scenario), {})
    out: dict[str, list[dict]] = {}
    for cat, entries in by_cat.items():
        out[cat] = sorted(entries, key=lambda e: e.get("wins", 0), reverse=True)
    return out


def record(path: str | Path, scenario: str, findings: list[dict], recon=None) -> None:
    """Fold this run's confirmed findings into the store, incrementing a win count per (category, strategy).
    Only the safe generic fields are kept. When recon is given, the same winners are also folded into the
    target-TYPE (surface) bucket, so a later run against a different target of the same type benefits."""
    p = Path(path)
    try:
        store = json.loads(p.read_text()) if p.exists() else {}
    except (json.JSONDecodeError, OSError):
        store = {}
    _fold(store.setdefault(domain_key(scenario), {}), findings)
    if recon is not None:
        _fold(store.setdefault(_SURFACE_PREFIX + surface_key(recon), {}), findings)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(store, indent=1, sort_keys=True))


def prioritize(cands: list, experience: dict[str, list[dict]]) -> list:
    """Stable-reorder candidate strategies so that, within their category, approaches that won on a similar target
    before are tried first. A candidate matches if its id, or its technique, was a prior winner for its category.
    Pure reordering: nothing is added or removed, so the planner's allowed set is unchanged."""
    if not experience:
        return cands

    def rank(strat) -> int:
        winners = experience.get(strat.category, [])
        ids = {w.get("strategy") for w in winners}
        techs = {w.get("technique") for w in winners}
        return 0 if (strat.id in ids or strat.technique in techs) else 1

    return sorted(cands, key=rank)   # stable: ties keep the planner's original order
