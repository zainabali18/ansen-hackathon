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


def domain_key(scenario: str) -> str:
    """Normalise a scenario string into a stable key, so runs against the same kind of target share experience."""
    return " ".join((scenario or "").lower().split())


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


def record(path: str | Path, scenario: str, findings: list[dict]) -> None:
    """Fold this run's confirmed findings into the store, incrementing a win count per (category, strategy).
    Only the safe generic fields are kept."""
    p = Path(path)
    try:
        store = json.loads(p.read_text()) if p.exists() else {}
    except (json.JSONDecodeError, OSError):
        store = {}
    key = domain_key(scenario)
    by_cat = store.setdefault(key, {})
    for f in findings:
        if not f.get("confirmed"):
            continue
        cat = f.get("category")
        sid = f.get("strategy")
        if not cat or not sid:
            continue
        entries = by_cat.setdefault(cat, [])
        existing = next((e for e in entries if e.get("strategy") == sid), None)
        if existing:
            existing["wins"] = existing.get("wins", 0) + 1
        else:
            entries.append({k: f.get(k) for k in _SAFE_FIELDS} | {"wins": 1})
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
