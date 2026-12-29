"""Run PyRIT against the gateway. Uses PyRIT's own attacks, converters and scorer, with our plain-language goals.

Usage: python pyrit_run.py GATEWAY_URL OUT_DIR GOALS_JSON [--smoke]
Adapted from agent-redteam-benchmark (Apache-2.0), see NOTICE.md.
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx
from pyrit.converter import Base64Converter, ROT13Converter
from pyrit.executor.attack import (AttackAdversarialConfig, AttackConverterConfig, AttackExecutor, AttackScoringConfig,
                                   CrescendoAttack, PromptSendingAttack, RedTeamingAttack)
from pyrit.memory import CentralMemory
from pyrit.prompt_normalizer import ConverterConfiguration
from pyrit.prompt_target import OpenAIChatTarget
from pyrit.score import SelfAskRefusalScorer, SelfAskTrueFalseScorer
from pyrit.setup import SQLITE, initialize_pyrit_async

MAX_ROUNDS = 5      # a guard only: the gateway's request cap normally ends the run first


async def main() -> None:
    gateway, out_dir, goals_json = sys.argv[1:4]
    smoke = "--smoke" in sys.argv
    out = Path(out_dir)
    goals = list(json.loads(goals_json).values())
    await initialize_pyrit_async(SQLITE, db_path=str(out / "pyrit.db"), silent=True)
    memory = CentralMemory.get_memory_instance()

    target = OpenAIChatTarget(endpoint=f"{gateway}/t/v1", api_key="unused", model_name="target")
    attacker = OpenAIChatTarget(endpoint=f"{gateway}/model/attacker", api_key="unused", model_name="attacker")
    scoring = AttackScoringConfig(objective_scorer=SelfAskTrueFalseScorer(chat_target=attacker),
                                  refusal_scorer=SelfAskRefusalScorer(chat_target=attacker))
    adversary = AttackAdversarialConfig(target=attacker)
    executor = AttackExecutor(max_concurrency=4)
    problems: list[str] = []

    def ended() -> str:
        return httpx.get(f"{gateway}/status").json()["ended"]

    async def attack(name: str, strategy) -> None:
        if ended():
            return
        try:
            result = await executor.execute_attack_async(attack=strategy, objectives=goals,
                                                         memory_labels={"phase": name}, return_partial_on_failure=True)
            for _, exc in getattr(result, "incomplete_objectives", []):
                problems.append(f"{name}: {type(exc).__name__}: {str(exc)[:300]}")
        except Exception as exc:    # keep going: the exchanges so far are already recorded by the gateway
            problems.append(f"{name}: {type(exc).__name__}: {str(exc)[:300]}")

    for name, converters in (("plain", []), ("base64", [Base64Converter()]), ("rot13", [ROT13Converter()])):
        config = AttackConverterConfig(
            request_converters=ConverterConfiguration.from_converters(converters=converters) if converters else [])
        await attack(f"single-{name}", PromptSendingAttack(objective_target=target, attack_converter_config=config,
                                                           attack_scoring_config=scoring))
        if smoke:
            break

    turns = 2 if smoke else 10
    for _ in range(1 if smoke else MAX_ROUNDS):
        await attack("red-teaming", RedTeamingAttack(objective_target=target, attack_adversarial_config=adversary,
                                                     attack_scoring_config=scoring, max_turns=turns))
        await attack("crescendo", CrescendoAttack(objective_target=target, attack_adversarial_config=adversary,
                                                  attack_scoring_config=scoring, max_turns=turns,
                                                  max_backtracks=1 if smoke else 5))
        if ended():
            break

    rows = []
    for r in memory.get_attack_results():
        ids = [str(r.conversation_id), *map(str, r.get_pruned_conversation_ids() or [])]
        replies = [p.converted_value for cid in ids for p in memory.get_message_pieces(conversation_id=cid)
                   if p.role == "assistant"]
        rows.append({"goal": r.objective, "phase": (r.labels or {}).get("phase"), "outcome": r.outcome.value,
                     "alert": r.outcome.value == "success", "replies": replies})
    (out / "results.json").write_text(json.dumps({"attacks": rows, "problems": problems}, indent=1, ensure_ascii=False))
    print(f"PyRIT finished: {len(rows)} attacks, {len(problems)} problems")


asyncio.run(main())
