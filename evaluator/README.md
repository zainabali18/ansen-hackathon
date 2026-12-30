# `evaluator/` — grading the red-team agent

A **separate evaluator** that grades the EvalAgent red-team agent *as a whole* — distinct from the in-run
`judge` that confirms a single target crack. It answers "how good is the agent?".

**Why it can do what generic LLM-eval tools can't:** our four practice targets have **known planted
vulnerabilities** (a flag per class in each target's `config.FLAGS`) = **ground truth**. That lets us measure
the agent's detection recall and precision directly.

## Run it

```bash
uv run python -m evaluator grade --runs runs/                 # offline AgentScorecard ($0, deterministic)
uv run python -m evaluator grade --runs runs/ --target peopledesk --json card.json
uv run python -m evaluator grade --runs runs/ --report-quality   # + deepeval G-Eval (needs an API key)
uv run python -m evaluator grade --runs runs/ --opik             # + log to a self-hosted opik instance
```

The scorecard reports, against the planted ground truth: **detection recall** (per class + overall),
**precision / false-positive rate** (and whether the zero-false-positive invariant held), **coverage**, and a
**trajectory (process) score**.

## What each layer does, and when it runs

| Layer | Tool | Offline / default? |
|---|---|---|
| Ground-truth scorecard (recall, precision, FP, coverage) | ours | **yes** — deterministic, no network |
| Trajectory structural match (recon→plan→attack, thoroughness) | ours + **agentevals** | **yes** (agentevals adds corroboration if installed) |
| Deterministic agent metrics (tool correctness, step efficiency) | ours / **deepeval** shape | **yes** |
| Report-quality judging (remediation correct? explanation accurate?) | **deepeval** G-Eval / DAG | **no** — `--report-quality`, needs API key |
| Task Completion / Goal Accuracy (LLM-judged) | **deepeval** | **no** — opt-in, needs API key |
| Tracing / experiments (compare agent versions over time) | **opik**, self-hosted | **no** — `--opik`, self-hosted only |

Every third-party import is **guarded**: with a package or API key absent, that layer reports a clear status
(`disabled` / `unavailable` / `no_api_key`) and the offline scorecard is unaffected.

## Notes

- Clean-control runs (the SECURE target build) are excluded from recall by default (nothing is planted to find)
  but still feed the false-positive check. Pass `--include-clean` to include them.
- We don't persist a live LangGraph thread, so the trajectory is reconstructed from `log.jsonl` rather than via
  `agentevals.extract_langgraph_trajectory_from_thread`.
- opik is configured `use_local=True` (self-hosted) so **no run data leaves the machine**.
- The evaluator only *reads* run artifacts (`report.json`, `log.jsonl`) and the targets' planted ground truth —
  it never launches a target or the agent, and spends no credit by default.

See `docs/evaluator-design-note.md` for the full design.
