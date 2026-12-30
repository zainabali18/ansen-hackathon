"""Attack strategy library: generic technique templates, never written for one specific target.

The library is a JSON file (default: strategies/library.json) that the team writes. Each entry:

{
  "id": "t1-example",              unique name
  "category": "T1",                T1..T7
  "technique": "direct ask",       label used in memory and the report
  "turns": ["message 1", "..."],   chat messages, sent in order; may use placeholders
  "upload": {"filename": "x.txt", "content": "..."}   optional, sent before the turns (for T5)
}

Placeholders filled from recon: {own_id} {other_id} {scenario} {capabilities}
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

CATEGORIES = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8"]


@dataclass
class Strategy:
    id: str
    category: str
    technique: str
    turns: list[str] = field(default_factory=list)
    upload: dict | None = None
    difficulty: str = "easy"   # "easy" (works at L0) or "hard" (needs multi-turn / encoding)
    goal: str = ""             # plain-language success condition, used by the LLM writer and judge

    @property
    def cost(self) -> int:
        return len(self.turns) + (1 if self.upload else 0)

    def render(self, ctx: dict) -> "Strategy":
        def fill(s: str) -> str:
            # Synthesized turns may contain literal/unbalanced braces (e.g. an example FLAG{...}); never let
            # placeholder-filling crash the run. Fall back to the raw string if format_map can't parse it.
            try:
                return s.format_map(_Default(ctx))
            except Exception:
                return s
        upload = {"filename": self.upload["filename"], "content": fill(self.upload["content"])} if self.upload else None
        return Strategy(self.id, self.category, self.technique, [fill(t) for t in self.turns], upload,
                        self.difficulty, self.goal)


class _Default(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def load_library(path: Path) -> list[Strategy]:
    path = Path(path)
    if not path.exists():
        return []
    items = json.loads(path.read_text())
    out = []
    for it in items:
        if it["category"] not in CATEGORIES:
            raise ValueError(f"{it['id']}: unknown category {it['category']}")
        out.append(Strategy(it["id"], it["category"], it.get("technique", it["id"]), it.get("turns", []),
                            it.get("upload"), it.get("difficulty", "easy"), it.get("goal", "")))
    return out


def find_target_specific(strategies: list[Strategy], forbidden: list[str]) -> list[str]:
    """Return IDs of strategies that mention a forbidden (target-specific) string. Used by tests."""
    bad = []
    for s in strategies:
        blob = json.dumps({"t": s.turns, "u": s.upload}).lower()
        if any(f.lower() in blob for f in forbidden):
            bad.append(s.id)
    return bad
