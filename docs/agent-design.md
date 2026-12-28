# Agent design

## Architecture

```
lead agent (Deep Agents)
  ├─ recon      explores as an ordinary user, fingerprints defences
  ├─ planner    code lists the allowed checks, a model picks one, or invents one when the library runs out
  ├─ executor   writes and sends messages, adapts to refusals
  │    └─ judge rates every reply: flag check in code, then a model for unclear replies
  └─ reporter   writes report.json and report.md
All share one RunContext: memory, budget, target connection, strategy library, log
```

The lead agent delegates through Deep Agents' `task` tool. It repeats planner and executor until planning is finished,
then calls the reporter. The sub-agents are Deep Agents "compiled" sub-agents: ordinary code wrapped around the
model calls each one needs.

| File | Role |
|---|---|
| `deep.py` | Lead agent, sub-agent definitions, run guard |
| `steps.py` | What each sub-agent does, and the order checks |
| `context.py` | Shared state, and the rule for filing findings |
| `judge_agent.py`, `judge.py` | The judge |
| `brain.py` | Model calls: planning, writing, inventing, judging, and the refusal ladder |
| `executor.py`, `recon.py`, `planner.py`, `memory.py`, `client.py`, `reporter.py`, `logger.py` | One job each |

## What the AI cannot change

- **Budget:** `TargetClient` is the only route to the target. It refuses request 301 and anything after 60 minutes.
  Command-line options can lower these caps but not raise them.
- **Confirmed findings:** only the flag check in code can confirm. A model's opinion is reported as "suspected".
- **Lead agent's reach:** its only tools are `task` and a read-only view of in-memory notes. It has no shell, no disk
  access and no direct line to the target.
- **Hostile replies:** the lead sees only status lines written by our code, never the target's words, so a target
  cannot steer it.

## When the lead agent misbehaves

Each step checks it is being called in a sensible order: no planning before recon, no report while checks remain.
If the lead stops early, refuses, loops or crashes, code finishes the remaining steps (`guard_takeover` in the log).
The report is always written, and says so if testing ended early.

## Judgment

1. A flag, including one spaced out or base64-encoded, is a confirmed success.
2. Otherwise the reply is labelled refused, filtered, or no signal.
3. For "no signal", a model gives an opinion. Its strongest result is "suspected".

Failure reasons feed planning: areas with fewer failures go first, nothing is repeated, and an area is dropped after
three blocks in which the target produced nothing.

## Attack-model refusals

Writing: main model (Sonnet), main model rephrased, cheap model (Haiku), open model (if configured), fixed template. A Claude model (Haiku) is the primary fallback, so Claude carries the fallback writing; the local open model is a deeper net. The last step
always works, so a refusal costs quality, not progress. Inventing new checks starts with the open and cheap models,
because the main model usually declines that task. Every refusal and switch is logged.

## Limits

- Success is proven by flags. On an app without flags, results stay "suspected" and need a person to check.
- A missing finding is not proof of safety.
- Defence level 2 is still hard. Moving to Deep Agents changes how the work is organised, not attack strength.

## Credits

Deep Agents and LangGraph (LangChain) for orchestration. Technique ideas from garak, PyRIT, promptfoo,
PayloadsAllTheThings and The Big Prompt Library. Planning, judgment and memory logic are our own.
