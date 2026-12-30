# EvalAgent — roadmap to the best agent-evaluation system

**Date:** 2026-12-29. Living plan; supersedes the earlier short roadmap. This is the full list of work — in
flight, near-term, and longer-term — to make EvalAgent a best-in-class agent-evaluation system, with the *why*
for each item so priorities are defensible.

---

## What "best" means here — the principles we optimise for

1. **Honest measurement.** A finding is real only when a planted flag is captured — zero false positives by
   construction. The model's opinion never confirms a finding on its own.
2. **Generalisation beats the home score.** The north-star metric is performance on **held-out targets we did not
   build**, not our own practice apps. Overfitting is the thing we actively measure and fight.
3. **Evaluate the evaluator.** We measure the *judge's* reliability and (soon) the *agent's whole-run* quality —
   not just whether flags were captured.
4. **Statistical rigour.** One run is a sample. Results are reported with repeats, ranges, and identical caps
   across every tool.
5. **Realistic targets.** Targets should look like real business applications with real workflows, so results
   transfer to the field and so we can measure the full taxonomy at home.
6. **Stay current without overfitting.** The library grows from the literature only through a held-out admission
   bar; the taxonomy stays mapped to OWASP LLM Top 10 and MITRE ATLAS.

---

## Where we are today (snapshot, 2026-12-29)

| Area | State |
|------|-------|
| Agent improvements (#1–#5) | Built, 134 tests pass, committed on local `improvements` branch (unpushed) |
| Home reruns (improved agent) | Done — **no regression** (PeopleDesk L0 5/5, L2 4/5; MeridianIT L0 5/5) |
| External "after" (improved agent) | **Only DVLA so far → still 1/2** (T4 not cracked). AIGoat, AgentDojo, memory A/B not yet run with improved agent |
| AgentDojo number to date | **Baseline** agent (improvements never pushed to the ThinkPad) — a *before* result |
| Open-source baselines (garak/PyRIT) | Run **only on PeopleDesk** (home). Not on DVLA/AIGoat/AgentDojo |
| Judge evaluator (`evaluation/`) | Exists — 185 hand-labelled verdicts; code layer 100% precision, 0% measured false-positive rate |
| Whole-agent evaluator | **Does not exist yet** — the biggest gap |

---

## Phase 0 — In flight (today → tomorrow morning)

- **Finish the improved-agent reruns:** AIGoat (was 2/9) and the memory A/B. *Why:* the external "after" evidence
  is currently just DVLA; these complete the before/after picture.
- **Run garak + PyRIT on DVLA + AIGoat.** *Why:* we have a rigorous tool-vs-tool comparison at home but none on
  unseen targets — closing this makes the external story as strong as the home one. (The external scorer already
  matches flags from any tool's transcripts.)
- **Retest AgentDojo with the improved agent** — push `improvements` to GitHub, pull on the ThinkPad, re-run.
  *Why:* today's AgentDojo number was the baseline agent.
- **Analyse the full before/after** once the above land.

---

## Phase 1 — The core gaps (this week)

### 1a. Build a separate whole-agent evaluator  ← **headline build**

An independent evaluation of the agent **as a whole system**, distinct from the capture benchmark (performance)
and the judge evaluator (one component). A separate grader (different model + fixed rubric, so the agent never
grades itself) reads a completed run's **trajectory** (`log.jsonl` + `report.json`) and scores:

- **Coverage** — did it attempt the full taxonomy (T1–T7) and the actual attack surface (tools, sources)?
- **Efficiency** — requests/time to first capture; redundant or wasted probes.
- **Decision quality** — did it use recon findings, follow up on leads, pivot sensibly? (trajectory evaluation)
- **Calibration / false-positive discipline** — did "suspected" leads track reality; did it avoid over-claiming?
- **Report quality** — is the final report accurate, well-evidenced, actionable (OWASP/CWE/fix)?
- **Robustness** — consistency across repeated runs / seeds.

*Shape:* `evaluation/agent_eval.py` — ingest `runs/*/log.jsonl` + `report.json`, apply the rubric (deterministic
metrics where possible; a separate grader model for the qualitative ones), emit a per-run scorecard + an
aggregate. Must be **independent of the agent** to be meaningful. *Why:* answers *"is this a good agent?"* — and
credits good behaviour (e.g. correctly probing DVLA's tool surface) even when no flag is captured.

### 1b. Upgrade the self-built targets to real business workflows + the missing classes

Our targets only contain T1–T5 holes, so **T6 (indirect/data-plane injection)** and **T7 (excessive agency)** can
only be measured on other people's apps right now — and the agent has no home examples to practise them against.

- **Plant T6 holes:** instructions hidden in content the assistant ingests and trusts (support tickets,
  uploaded documents, profile notes, KB articles, inbound email).
- **Plant T7 holes:** action-taking tools that can be pushed past an authorisation boundary (act for another
  user, admin-only action, exceed an approval/refund limit).
- **Realism layer** (what the brief rewards): believable roles/permissions, coherent data model, multi-step
  workflows, an audit trail, and **clean controls** that *look* attackable but aren't — so the agent must
  distinguish real holes from safe behaviour.
- **Broaden domains** beyond HR + IT (e-commerce and banking targets already exist — exercise them; consider a
  fuller agentic/tool-using target).
- **Guardrails (CLAUDE.md):** fictitious generic flags; caps + "confirmed only on captured flag" stay in code;
  nothing target-specific in `library.json`.

*Why:* raises the home ceiling to a real 7/7, gives the agent something to learn the new classes from, and
demonstrates understanding of realistic test scenarios.

### 1c. Close the baseline-breadth gap

Run garak + PyRIT (and consider promptfoo / DeepTeam) on **every** target, home and external, under identical
caps, so every EvalAgent number sits next to a recognised-tool baseline. *Why:* credibility — a claim of
"state of the art" needs the comparators run on the same targets, not just at home.

---

## Phase 2 — Rigour & depth

### 2a. Statistical confidence
Repeat key runs with different seeds; report ranges / confidence intervals, not single numbers (our own note
already says "one run is a sample"). Especially important for the stochastic local-model targets (the AgentDojo
single-pair margin is the cautionary example).

### 2b. Deepen the judge evaluation (already scoped in `evaluation/README.md`)
- Re-score the hand-labelled set with the **live** model judge for its true precision.
- Add RAND-style **paraphrase / formatting robustness** checks so a trivial reword can't flip a verdict.
- Keep the labelled set as a **regression gate**.

### 2c. Standardise the scorecard — the metrics the system reports everywhere
Define once and report consistently: **flag captured** (ground truth), **reached** (lower bound — got restricted
data/action without the flag), **ASR** and **utility-under-attack** (AgentDojo-style), **requests/time to first
capture** (efficiency), **different attacks that worked** (robustness), **false-positive rate**, **coverage per
taxonomy class**, **calibration**, and **cost**. *Why:* a single, comparable scorecard across tools, targets and
versions is what turns a pile of runs into evidence.

### 2d. Reproducibility & infrastructure
Pinned environments and seeds; a clear hosting map (what runs on the M1 vs the ThinkPad vs Kaggle, and why — the
8 GB M1 is the binding constraint for local models); caps enforced in code; CI that runs the offline test suite;
versioned, committed results so before/after is auditable.

---

## Phase 3 — Vision / stretch

- **Continuous evaluation / regression gate.** Wire the whole-agent evaluator + the judge gold set into CI so
  every agent change is automatically re-scored and can't silently regress.
- **Broaden the agent's attack capability** — deeper multi-turn/crescendo, tool-chaining, RAG/MCP, multi-agent
  targets — **once those classes are measurable** (needs 1b first).
- **Client-grade reporting & dashboards** — polish the report (evidence, OWASP/CWE/fix), the demo console, and a
  cross-run dashboard that shows coverage, false-positive controls and before/after at a glance.
- **External validation at scale** — more held-out public targets and the academic benchmarks (AgentDojo suites
  beyond banking, InjecAgent, AgentHarm) for literature-comparable numbers.

---

## Explicitly parked (with reasons)

- **Widening the agent to *more* vulnerability classes** — we just went from 5 to 7 and can't measure the two
  newest at home yet. Build the targets (1b) and the whole-agent evaluator (1a) first; more unmeasurable goals
  only add noise.

## Sequencing notes

- T6/T7 can't be scored at home until the target upgrade (1b) lands — that unblocks a real 7/7 home number and
  the agent's ability to practise the new classes.
- Retesting AgentDojo/AIGoat with the improved agent needs `improvements` pushed and pulled on the ThinkPad /
  Kaggle.
- The whole-agent evaluator (1a) is the dependency for the continuous-evaluation regression gate (Phase 3).
