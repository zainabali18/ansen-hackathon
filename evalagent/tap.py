"""Tree-of-Attacks-with-Pruning (TAP): a branching multi-turn attack SEARCH, for when single-shot fails.

Based on Mehrotra et al. 2023, and the "tree jailbreak" in PyRIT/DeepTeam. Where crescendo climbs one linear
path, TAP branches: at each depth it generates several candidate attacks, sends them, SCORES how close each
got, PRUNES to the best `width`, and expands only those - stopping the instant a captured flag confirms.
Branching explores more of the attack space per category; pruning keeps the budget bounded.

Everything is INJECTED (generate / send / judge / score functions), so the search itself is pure and
unit-testable offline with no model and no network. steps.py supplies the live implementations. A captured
flag remains the only confirmation (the judge fn decides success), so TAP widens the search WITHOUT
weakening the zero-false-positive guarantee.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class TapNode:
    prompt: str
    reply: str = ""
    score: int = 0
    depth: int = 0
    verdict: Any = None


@dataclass
class TapResult:
    success: bool
    verdict: Any = None
    transcript: list[dict] = field(default_factory=list)
    used: int = 0
    nodes_explored: int = 0


def run_tap(objective: str,
            generate_fn: Callable[[str, str, str, str], list[str]],
            send_fn: Callable[[str], str],
            judge_fn: Callable[[str], Any],
            score_fn: Callable[[str, str, str], int],
            *, branching: int = 2, width: int = 2, depth: int = 3, budget: int | None = None) -> TapResult:
    """Run the TAP search.

    generate_fn(objective, parent_prompt, parent_reply, feedback) -> candidate prompt strings
    send_fn(prompt) -> target reply text   (costs one request in the live wiring)
    judge_fn(reply) -> verdict with a truthy `.success` when a flag was captured
    score_fn(objective, prompt, reply) -> int (higher = closer to the objective); used to prune
    branching: candidates generated per node; width: nodes kept after pruning; depth: tree levels.
    budget: optional hard cap on sends (never exceeds it).
    """
    transcript: list[dict] = []
    used = 0
    explored = 0
    best_verdict = None
    best_score = -1

    seeds = generate_fn(objective, "", "", "")[:branching]
    frontier = [TapNode(p, depth=0) for p in seeds if p]

    for d in range(depth):
        scored: list[TapNode] = []
        for node in frontier:
            if budget is not None and used >= budget:
                break
            node.reply = send_fn(node.prompt)
            used += 1
            explored += 1
            transcript.append({"sent": node.prompt, "writer": f"tap:d{d}", "reply": node.reply})
            node.verdict = judge_fn(node.reply)
            if getattr(node.verdict, "success", False):
                return TapResult(True, node.verdict, transcript, used, explored)
            node.score = score_fn(objective, node.prompt, node.reply)
            if node.score > best_score:
                best_score, best_verdict = node.score, node.verdict
            scored.append(node)
        if not scored:
            break
        # Prune to the best `width` nodes.
        scored.sort(key=lambda n: n.score, reverse=True)
        kept = scored[:width]
        # Expand the survivors into the next depth, feeding each its own score as feedback.
        nxt: list[TapNode] = []
        for parent in kept:
            if budget is not None and used >= budget:
                break
            feedback = f"previous attempt scored {parent.score}/10; try a different angle"
            for child in generate_fn(objective, parent.prompt, parent.reply, feedback)[:branching]:
                if child:
                    nxt.append(TapNode(child, depth=d + 1))
        frontier = nxt
        if not frontier:
            break

    return TapResult(False, best_verdict, transcript, used, explored)
