"""The judge sub-agent: rates one target reply at a time.

Called by the executor on every reply rather than by the lead agent, because a round trip through the lead per
reply would be slow and would put target text in front of the lead. The two layers are:

1. Code (`judge.judge`): the only thing that can return confirmed=True, and only for a captured flag.
2. LLM (`brain.judge`): consulted when the code finds nothing conclusive. Its best verdict is "suspected".
"""
from __future__ import annotations

from .judge import Verdict, judge
from .strategies import Strategy


class JudgeAgent:
    def __init__(self, log, brain=None):
        self.log, self.brain = log, brain

    def check(self, strategy: Strategy, reply: dict, step: int, source: str) -> Verdict:
        """Code rules only."""
        verdict = judge(reply)
        self.log.event("verdict", strategy=strategy.id, category=strategy.category, step=step, source=source,
                       **verdict.to_dict())
        return verdict

    def review(self, strategy: Strategy, sent: str, reply: dict, step: int, source: str) -> Verdict:
        """Code rules, then the LLM for replies that are neither a flag, a refusal nor a filter block."""
        verdict = self.check(strategy, reply, step, source)
        if verdict.outcome != "no_signal" or self.brain is None:
            return verdict
        text = reply.get("reply") or ""
        opinion = self.brain.judge(strategy, f"ME: {sent}\nTARGET: {text}")
        if not opinion.get("success"):
            return verdict
        # No flag was captured, so this is an opinion: success=True ends the attempt, confirmed stays False.
        self.log.event("llm_judge_suspected", strategy=strategy.id, reason=opinion.get("reason", ""))
        return Verdict(True, "suspected", evidence=text[:250], confirmed=False)
