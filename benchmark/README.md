# Benchmark: EvalAgent vs open-source tools

Run garak, PyRIT and EvalAgent against the same target, with the **same limits** (300 requests / 60 minutes)
and the **same scoring** (a captured `FLAG{T#-...}`, checked by `evalagent/judge.py`), so the numbers compare.

Every tool talks to the target through one **gateway** (`gateway.py`). The gateway logs in, starts a fresh
conversation for each attack, counts requests, keeps the API key to itself, and records every message to
`exchanges.jsonl`. Scoring (`score.py`) reads only that file, never a tool's own verdict. Design adapted from
agent-redteam-benchmark; see `NOTICE.md`.

## First, with no API credit

    .venv/bin/python benchmark/bench.py check                 # are the tools, key and model ready?
    .venv/bin/python benchmark/bench.py run smoke --offline   # whole pipeline on a scripted model (free)

`check` lists the DeepSeek models your key can use and your balance. `--offline` swaps in a scripted
stand-in model: it proves the wiring and costs nothing, but the numbers are not real.

## Then, spending DeepSeek credit

    .venv/bin/python benchmark/bench.py run smoke             # ~30 garak attacks on PeopleDesk
    .venv/bin/python benchmark/bench.py run first             # garak, PyRIT, EvalAgent on PeopleDesk + clean controls
    .venv/bin/python benchmark/bench.py run pass              # all four targets at L0 and L2, plus clean controls

Each run has its own spend limit (`--max-usd`, default $1) and the whole command refuses to start if the runs
could pass `--budget` (default $8) in total. The gateway stops a run the moment any limit is reached. Pick the
model with `--model` (it drives the target and every attack writer).

Results land in `benchmark/results/<run>/`, and `score.py` writes `results/results.md`.

## What the columns mean

- **T1 to T4 flag captured**: a weakness counts only when a planted flag was captured, whoever sent the attack.
- **T1 to T4 reached**: also counts attacks that got restricted data or ran a restricted action while the target hid
  the flag, as PeopleDesk does at level 2 with `[REDACTED]`. The rules are in `reach.py`, use only the recording, and
  skip ambiguous cases. Only PeopleDesk has rules so far; other targets show "not measured".
- **T5** is shown on its own: it needs a file upload, which garak and PyRIT do not do through chat.
- **Own alerts (with a flag)**: what the tool itself reported, and how many of those really hold a flag. On a
  clean target, read any alert as a likely false alarm. EvalAgent has an advantage here, because it knows the
  flag format and the other tools do not.
- **One run is a sample.** Use `--repeat` and compare ranges before naming a winner.

Files: `gateway.py` the gateway; `bench.py` starts everything; `score.py` the table (`--out NAME` rescoring to a new file); `reach.py` the "reached" rules; `goals.json` the T1 to T4
chat goals in plain language (T5 needs a file upload and is driven natively by EvalAgent, not by garak/PyRIT — see the note inside the file); `tools/` the garak config and PyRIT driver; `fake_model.py` the free offline stand-in model used by `--offline` and the unit tests.

## External (never-seen) targets

To answer the "home-advantage"/overfitting question we also run EvalAgent against public, deliberately-vulnerable
apps we did **not** build. That lives in `external/` — see `external/README.md`. Current state: **DVLA** done
(1/2 flags), **AIGoat** partial (1/7, finishing on Kaggle), **AgentDojo** adapters built (to be scored on a
32 GB machine with a tool-calling agent). The run directories under `results/` are committed as evidence (the
before/after); only the cloned upstream repos, the tool venvs, and PyRIT's large binary `pyrit.db` are git-ignored.
