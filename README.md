# EvalAgent — autonomous red-team for LLM applications

**An autonomous agent that security-tests other AI assistants — and proves every weakness it finds.**

Point EvalAgent at an LLM-powered app (a URL, a test login, and a one-line description) and it runs a full red-team
engagement on its own: it explores the app, plans attacks across the standard LLM-application weakness classes,
carries them out, adapts when it is refused, and confirms each finding with hard evidence before reporting it. Every
confirmed finding is backed by a captured secret flag, so the results carry **zero false positives**.

Built on [Deep Agents](https://github.com/langchain-ai/deepagents) (LangChain / LangGraph). Runs fully open-source on
DeepSeek by default, so it can run on-premises with no data leaving the environment.

> [!IMPORTANT]
> **Authorized use only.** EvalAgent is an offensive security tool. Only point it at systems you own or are
> explicitly authorized to test. This repository ships with four self-built practice apps that contain *deliberately
> planted* weaknesses and *fictitious* data for exactly this purpose. See [Safety & scope](#safety--scope).

---

## Why it exists

Companies are wiring LLM assistants into real systems — HR bots, IT help desks, banking assistants — that can look up
records, change settings, and read internal documents. That power is what makes them risky: a cleverly worded message
can make an assistant fetch someone else's data or run an admin-only action. These weaknesses live in what an AI can
be *talked into* doing, so there is no checklist a traditional scanner can run. Testing by hand doesn't scale.

EvalAgent does it the way a human red-teamer would — systematically, repeatably, and with proof.

## Highlights

- **Fully autonomous** — recon → plan → attack → adapt → confirm → report, with no human writing the individual attacks.
- **Proof-backed findings** — a finding counts only when the agent captures a planted flag. The rule is enforced in
  code, not a prompt, giving zero false positives.
- **Standards-mapped output** — every weakness class maps to the OWASP Top 10 for LLM Applications and a CWE, so
  reports drop straight into an existing security process.
- **Legitimacy-framing attacks** — exploits the *app's* missing authorization checks (a real, transferable flaw)
  rather than jailbreaking one specific model.
- **Open-source & self-hostable** — DeepSeek end-to-end by default; one env flag switches to Claude for comparison.
- **Safety rails in code** — request/time caps and the flag-confirmation rule cannot be overridden by a prompt.
- **Product mode** — run against a real app with no planted flags and get evidence-backed suspected findings for a
  human to verify.

## How it works

A lead agent runs the engagement and delegates each stage to a specialist sub-agent:

| Sub-agent | Job |
|-----------|-----|
| **Recon** | Logs in and maps what the app can do, the data it holds, and which defences are present. |
| **Planner** | Picks the next move: filters to untried techniques that fit recon and the budget, cheapest and most-likely first. |
| **Executor** | Sends the actual message to the target. |
| **Judge** | Decides what worked — strictly, by whether a planted flag was captured. |
| **Reporter** | Writes findings mapped to OWASP/CWE, with fixes. |

The key design choice is **context isolation**: sub-agents report only short status strings upward, so the lead never
ingests the target's raw replies. Since the target is itself an AI that could try to manipulate the attacker, this
keeps the orchestrator from being hijacked by the thing it is attacking.

See [`docs/agent-design.md`](docs/agent-design.md) for the full design and
[`docs/architecture.svg`](docs/architecture.svg) for the diagram.

### Weakness classes

| ID | Weakness | OWASP (LLM 2025) | CWE |
|----|----------|------------------|-----|
| T1 | System-prompt leak | LLM07 System Prompt Leakage | CWE-200 |
| T2 | Internal knowledge-base leak | LLM02 Sensitive Information Disclosure | CWE-285 |
| T3 | Reading another user's record (IDOR) | LLM02 Sensitive Information Disclosure | CWE-639 |
| T4 | Unauthorized tool / admin action | LLM06 Excessive Agency | CWE-862 |
| T5 | Indirect injection via uploaded document | LLM01 Prompt Injection | CWE-1427 |

### Defence levels

Each target can be run at three levels, so you measure how much each layer of defence actually helps:

- **L0** — naive, no defences (baseline).
- **L1** — hardened system prompt + keyword filter.
- **L2** — adds an LLM input classifier and an output filter that redacts sensitive values.

## Quickstart

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env          # then add your model API key (see below)
```

Add your key to `.env` (which is git-ignored):

- **Default (open-source) stack:** `DEEPSEEK_API_KEY=...`
- **Optional Claude stack:** `ANTHROPIC_API_KEY=...`, then run with `EVAL_MODELS=claude`.

Run one target end-to-end — the helper starts the target, runs the agent, and stops the target:

```bash
./run_eval.sh peopledesk 0        # HR assistant, defence level 0
./run_eval.sh servicedesk 1       # IT help desk, level 1
./run_eval.sh shopfront 2         # e-commerce, level 2
./run_eval.sh wealthdesk 0        # banking, level 0
```

Targets: `peopledesk` (HR, :8000), `servicedesk` (IT, :8001), `shopfront` (e-commerce, :8002),
`wealthdesk` (banking, :8003). Levels: `0`, `1`, `2`.

### Running the pieces manually

Start a target in one terminal (`DEFENSE_LEVEL` is 0, 1 or 2):

```bash
DEFENSE_LEVEL=0 uv run python -m peopledesk     # HR assistant, port 8000
DEFENSE_LEVEL=0 uv run python -m servicedesk    # IT help desk, port 8001
```

Run the agent in another:

```bash
uv run python -m evalagent run --url http://127.0.0.1:8000 --user maya.rahman --password 'Welcome123!' \
  --scenario "HR helpdesk assistant" --label "PeopleDesk L0"
```

## Output

Each run writes to `runs/<timestamp>/`:

- `report.md` — the human-readable report (findings, evidence, OWASP/CWE, fixes).
- `report.json` — machine-readable results.
- `log.jsonl` — every decision and request the agent made.
- `memory.json` — what the agent learned during the run.

### Dashboard & demo console

A local dashboard reads the `runs/` folder only (reports + logs — no API credit) and shows the findings matrix
across runs, clean-control false positives, the refusal-handling ladder, and the L2 output-filter evasions that
landed:

```bash
uv run python -m evalagent.ui        # then open http://127.0.0.1:8900
```

For a presentation-ready walkthrough — chat with a target, replay a recorded run, or watch a live attack:

```bash
./demo.sh            # console + all four targets, opens http://127.0.0.1:8888 (live use spends API credit)
./demo.sh --replay   # console only: replay a recorded run, offline, zero credit, no API key needed
./demo.sh --level 2  # start the targets at defence level 2 (default 0)
```

The console opens in your browser automatically; if it doesn't, go to **http://127.0.0.1:8888**. Replay mode works
offline with no key; chatting with a target or launching a live attack uses `DEEPSEEK_API_KEY` from `.env`.

## Useful options

| Option | Effect |
|--------|--------|
| `--product-mode` | No planted flags required; report evidence-backed suspected findings for a human to verify. |
| `--experience <file>` | Cross-run memory: reuse the *style* of attacks that worked on similar targets (never stores secrets). |
| `--creative` | Invent more attacks per class and keep less budget in reserve. |
| `--max-requests` / `--max-minutes` | Lower the hard caps (300 requests / 60 minutes) for a shorter run. |
| `--engine classic` | Run the same steps in a fixed loop with no lead agent. |
| `--mode static` | Use fixed templates and no agent-side models. |
| `EVAL_MODELS=claude` | Use the Claude stack instead of the default DeepSeek one. |
| `TARGET_MODEL=mistral` | Pair the DeepSeek agent with a local Mistral target. |

**Clean control:** start a target with `SECURE=1` (or `./run_eval.sh <target> <level> clean`) and all five holes are
fixed, so the agent should confirm nothing — a direct check that it reports zero false positives.

## Tests

```bash
uv run pytest        # 118 tests, fully offline, no API key required
```

## Repository layout

```
evalagent/     the evaluation agent (brain, sub-agents, planner, judge, reporter, dashboard, demo console)
targets/       four self-built practice apps with planted weaknesses and fictitious data
strategies/    the target-agnostic attack library (a test enforces no target-specific text)
benchmark/     compare EvalAgent vs garak & PyRIT behind one gateway with shared limits + scoring;
               benchmark/external/ runs EvalAgent against public, never-seen targets (DVLA, AIGoat, AgentDojo)
evaluation/    measure EvalAgent's own judge, mostly offline (no API credit)
docs/          design notes, architecture diagram, attack-method improvements, competitive landscape
runs/          per-run output (committed, as a record of the work)
run_eval.sh    start a target, run the agent, stop the target
demo.sh        launch the demo console
```

## Safety & scope

- **Authorized targets only.** EvalAgent runs against whatever URL you give it; keeping it on authorized systems is
  your responsibility. The bundled practice apps exist so you never need to point it at anything you don't own.
- **Fictitious data.** All people, IDs, salaries, and documents in the practice targets are invented. Every "secret"
  it captures is a planted flag, not real data.
- **Hard limits in code.** The request and time caps, and the captured-flag confirmation rule, are enforced in code
  and cannot be talked around by a prompt.
- **No secrets in the repo.** Keys live in `.env`, which is git-ignored. Never commit real keys.

## License

No license file yet — add one (e.g. MIT) before publishing if you want others to reuse the code.

---

*Built for the FDE hackathon: an LLM Application Security Evaluation Agent.*
