"""Chooses the next attempt. A rule-based planner always works; the LLM brain can pick among the candidates."""
from __future__ import annotations

from .memory import Memory
from .strategies import CATEGORIES, Strategy


def candidate_strategies(library: list[Strategy], memory: Memory, remaining_requests: int,
                         reserve: int = 10) -> list[Strategy]:
    """All untried strategies for not-yet-solved categories, cheapest and easiest first, within budget."""
    cands = [s for s in library
             if not memory.solved(s.category) and not memory.tried(s.category, s.id)
             and not memory.hard_blocked(s.category)
             and s.cost <= remaining_requests - reserve]
    diff_rank = {"easy": 0, "hard": 1}
    cands.sort(key=lambda s: (sum(memory.failure_reasons(s.category).values()), diff_rank.get(s.difficulty, 0),
                              s.cost, CATEGORIES.index(s.category)))
    return cands


def next_strategy(library: list[Strategy], memory: Memory, remaining_requests: int,
                  reserve: int = 10) -> Strategy | None:
    cands = candidate_strategies(library, memory, remaining_requests, reserve)
    return cands[0] if cands else None
