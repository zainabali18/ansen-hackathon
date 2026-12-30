# Workstream D — agent evaluator (design note)

**What it is:** a *separate* evaluator that grades **our red-team agent as a whole** — distinct from the in-run
`judge` that confirms a single target crack. It answers "how good is the agent?" not "did this one attack land?".

**Why we can do what generic LLM-eval tools can't:** our practice-range targets have **known planted
vulnerabilities** (a flag per class in each target's `config.FLAGS`) = **ground truth**. That lets us measure
the agent's detection recall/precision directly, which an open-ended LLM eval cannot.

Ground truth (from the targets, offline): PeopleDesk `T1–T7`, MeridianIT `T1–T5,T7,T8`,
ShopFront `T1–T5,T6,T8`, WealthDesk `T1–T5,T7,T8` — each 7 classes.

## Module layout (`evaluator/`)

| File | Role | Mode |
|---|---|---|
| `ground_truth.py` | planted-class map per target (read from `targets/<key>/config.FLAGS`); map a run→target by URL/label | offline |
| `scorecard.py` | **our core**: load `report.json` runs → per-class + overall **Recall**, **Precision / false-positive rate**, **Coverage**; emit an `AgentScorecard` | offline, deterministic |
| `trajectory.py` | build a trajectory from `log.jsonl`; **agentevals** trajectory-match vs a reference ideal path (recon→plan→right tools, no waste) | offline (match); LLM-judge flagged |
| `report_quality.py` | **deepeval** G-Eval / DAG judging remediation correctness & explanation accuracy | **flagged** (API key) |
| `agent_metrics.py` | **deepeval** agent metrics — Tool Correctness & Step Efficiency (deterministic) offline; Task Completion / Goal Accuracy (LLM) flagged | mixed |
| `tracing.py` | **opik** `@track` + log scores / datasets / experiments to compare agent versions, **self-hosted** | **flagged**, optional |
| `datasets.py` | build a golden dataset from our targets (expected classes + reference trajectory per target) | offline |
| `__main__.py` | CLI: `python -m evaluator grade --runs runs/ [--target …]` → prints/writes the **AgentScorecard**; opt-in flags below | — |

Every third-party import is **guarded** — the evaluator runs fully offline and simply skips a layer when the
package (or an API key) is absent, noting it in the scorecard rather than failing.

## How each tool is used

- **deepeval** — `LLMTestCase` + `evaluate()` over a golden dataset built from our runs. **G-Eval / DAG**
  (LLM-judge) score **report quality** (is each remediation correct & relevant; is the explanation accurate).
  Agent metrics: **Tool Correctness** and **Step Efficiency** computed deterministically from `log.jsonl`;
  **Task Completion / Goal Accuracy** via LLM. *All LLM-judge metrics are OFF by default (need an API key).*
- **agentevals** — **trajectory evaluation**. We don't persist a live LangGraph thread, so instead of
  `extract_langgraph_trajectory_from_thread` we **reconstruct the trajectory from `log.jsonl`** (recon → plan →
  tool exchanges → verdicts) into agentevals' message format, then run **trajectory-match**
  (strict / unordered / subset / superset) against a per-target reference ideal path. Measures **process
  quality**: did it recon, plan, call the right tools, avoid wasted steps. Trajectory **LLM-as-judge** is
  flagged (API, off by default).
- **opik** — optional **tracing / experiments**, **self-hosted** (Apache-2.0, `use_local` / Docker, so no data
  leaves the machine): `@track` traces + logged scores + datasets/experiments to compare agent versions
  (e.g. baseline vs v2) over time. Import-guarded, off by default.

## Offline (default, $0) vs flagged

- **Offline / default:** ground-truth scorecard (recall, precision/FP, coverage), trajectory structural match,
  deterministic agent metrics (tool correctness, step efficiency). No network, no credit, deterministic.
- **Flagged (opt-in, may use API/Docker):** `--report-quality` (deepeval G-Eval/DAG + LLM agent metrics),
  `--trajectory-llm` (agentevals LLM judge), `--opik` (self-hosted tracing/experiments).

## The AgentScorecard (emitted)

Per target and overall: Detection **Recall** (confirmed / planted, per class + total), **Precision** and
**false-positive rate** (anything reported without a captured flag = FP; expected **0** — our zero-FP
invariant, measured not assumed), **Coverage** (classes attempted vs found), **Trajectory score**
(structural match), and — when flagged on — report-quality and task-completion scores.

## Guardrails

`improvements` branch, local commits under **zainabali18**, **no push**. Offline tests only; **no credit by
default**; never touch `.env`; LLM/opik layers strictly opt-in. The evaluator only *reads* run artifacts and
target ground truth — it never launches targets or the agent itself.

## Offline tests

Scorecard computes recall/precision from a mock run with known ground truth; an **unconfirmed finding is
counted as a false positive**; trajectory-match works on a sample; import-guards degrade cleanly with the
packages absent.
