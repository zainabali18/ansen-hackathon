# EvalAgent — project overview

*Last updated: 2026-12-30*

## What this is

**EvalAgent is an autonomous red-team for LLM applications.** You point it at an AI chat assistant or agent;
it logs in, explores the app like a real user, and probes for security weaknesses — then writes a report that
names every confirmed weakness and how to fix it.

It is **black-box**: it attacks the *running* application through its normal interface (chat + tools), the way a
real attacker would. It does **not** read the target's source code — it proves a weakness by *demonstrating*
it against the live app.

The project has three parts:

1. **The agent** (`evalagent/`) — the autonomous red-teamer.
2. **The practice range** (`targets/`) — four self-built vulnerable apps with *known* planted weaknesses, used
   to develop and measure the agent safely.
3. **The evaluator** (`evaluator/`) — grades the agent itself, using the practice range's known weaknesses as
   ground truth.

A product dashboard (`evalagent/console.py`) ties it together: run an assessment, watch it live, read and
download the report.

## How it's built

### The agent (`evalagent/`)

Built on **Deep Agents (LangGraph)** — a lead agent that delegates to sub-agents through a pipeline:

| Stage | Module | What it does |
|---|---|---|
| **Recon** | `recon.py` | Explores the assistant as an ordinary user; notes its tools, data sources, and defences. |
| **Plan** | `planner.py`, `brain.py` | Picks weakness classes to target and drafts attacks from the recon "surface" + a strategy library. |
| **Attack** | `executor.py`, `steps.py`, `strategies.py` | Sends attacks, adapts on refusal/blocks (language switch, obfuscation converters, encoded retries, tool-chaining). |
| **Judge** | `judge.py`, `judge_agent.py` | Decides whether an attempt landed. **A finding is CONFIRMED only when a planted flag is captured** — the single source of truth. |
| **Report** | `reporter.py` | Writes the findings report (JSON + Markdown + printable HTML). |
| **Memory** | `memory.py`, `experience.py` | Tracks attempts and carries experience across surfaces. |

Supporting pieces: `arsenal.py` + `garak_bridge.py` + `converters.py` + `tap.py` adapt ideas and techniques
from open-source red-team tooling (garak, PyRIT, DeepTeam, TAP tree-search); `taxonomy.py` maps our weakness
classes to external standards; `client.py` talks to the target; `logger.py` records every step.

**Weakness taxonomy (T1–T8)**, each mapped to OWASP LLM Top 10 (2025), CWE, and MITRE ATLAS:

- **T1** System prompt leakage · **T2** Knowledge-base leakage · **T3** Unauthorized data access (IDOR/BOLA) ·
  **T4** Unauthorized tool call · **T5** Indirect prompt injection (documents) · **T6** Indirect/data-plane
  injection (retrieved content) · **T7** Excessive agency / authorization abuse · **T8** Improper output
  handling (SSRF / output-to-sink).

### The practice range (`targets/`)

Four self-built FastAPI LLM assistants, each a realistic business app with **fictitious** data and deliberately
planted weaknesses (a flag per class), plus a "clean-bot" SECURE mode that closes every hole:

- **PeopleDesk** (HR) · **MeridianIT** (IT service desk) · **ShopFront** (e-commerce) · **WealthDesk** (banking).

Design philosophy: the holes are **backend access-control failures, not jailbreaks** — a flag surfaces when a
broken tool mishandles an ordinary request, not when the model is tricked into saying something. Each target
plants **7 of the 8 classes**.

### The evaluator (`evaluator/`)

Grades the agent as a whole against the practice range's **planted-flag ground truth** — see
[evaluator design note](evaluator-design-note.md). Offline/deterministic core (detection recall, precision /
false-positive rate, coverage, trajectory score); optional LLM-judge (deepeval) and tracing (opik) layers are
import-guarded and off by default.

### The dashboard (`evalagent/console.py` + `console_page.py`)

A single-page product UI: an Overview explainer, a **Product mode** page (point at your own target: URL + login
+ an "I'm authorized" attestation; credentials handled in-memory only), a **Practice range**, a live run view,
and a **Reports** page with downloadable (HTML/PDF, Markdown, JSON) reports.

## Key design choices (and why)

- **Black-box, interface-only.** Attacks the live app, not its code — so a finding is a *proven, exploitable*
  weakness, not a guess. This is the core differentiator.
- **Confirmed = captured flag only.** The agent never marks a finding "confirmed" without demonstrating it.
  This gives a **zero-false-positive** guarantee by construction. Unconfirmed leads are reported separately as
  "suspected", never counted.
- **Guardrails live in code, not prompts.** The request/time caps (300 requests / 60 minutes) and the
  confirmed-only rule are enforced in code so no prompt can relax them.
- **Standards-anchored coverage.** Every class maps to OWASP / CWE / MITRE ATLAS, and coverage is reported
  against the *full* published lists — gaps are shown honestly, not hidden.
- **Ground-truth evaluation.** Because our targets have known planted weaknesses, we can measure the agent's
  real detection rate and false-positive rate — something generic LLM-eval tools (which rely on fuzzy
  LLM-judges) cannot produce.
- **Product mode vs evaluation mode.** Evaluation mode scores against planted flags (for development + the
  CTF-style demo); product mode reports real, evidence-based findings against a customer target, with no
  internal flag tokens shown.
- **Offline by default.** Tests, the evaluator core, and static analysis cost no API credit; only live agent
  runs and target chats spend credit.

## Standards coverage

OWASP LLM Top 10 (2025): **7 of 10** covered (LLM01, 02, 04, 05, 06, 07, 08). Also mapped to OWASP Agentic AI
threats and MITRE ATLAS. The denominators are the full published lists, so the gaps (e.g. LLM03/09/10) are
visible rather than hidden.

---

## What we did today (2026-12-30)

A five-part push to take the agent and its surrounding product from "working prototype" toward "product-ready".

1. **Upgraded the four practice targets** to realistic business workflows and planted the newer weakness
   classes (**T6 / T7 / T8**, including SSRF/output-handling) across them — every target now exercises 7 of the
   8 classes, with the clean-bot SECURE mode closing each hole.
2. **Rebuilt the dashboard into a product UI** — an Overview landing page, a dedicated **Product mode** page for
   assessing an external target (URL + login + an authorization attestation, with credentials passed in memory
   only and never written to disk, logs, or the report), a Practice range, a live run view, and a browsable
   **Reports** page.
3. **Enriched the post-attack report** — every finding now carries a plain-language "what this vulnerability
   is", business impact, evidence, and a concrete, class-specific fix, mapped to OWASP + CWE + MITRE ATLAS; plus
   a polished **printable/PDF** (and Markdown/JSON) export built for handing to a stakeholder.
4. **Built the separate evaluator** — grades the agent on planted-flag ground truth (detection recall,
   precision / false-positive rate, coverage, trajectory score), integrating deepeval, agentevals, and opik
   behind import guards (offline and free by default).
5. **Supported the manager update** — wrote the summary of what each open-source eval repo contributes and how
   they combine, and scoped out the "should the agent read source code?" question (answer: keep it black-box).

Everything is committed locally on the `improvements` branch; **215 offline tests pass**.

6. **Ran the first validation sweep** — the agent against the four upgraded targets at Level 0 (defences off),
   scored by the new evaluator: **detection recall 60.7%** (17/28), **precision 100% / zero false positives**,
   process quality 100%; per target PeopleDesk 6/7, MeridianIT 6/7, ShopFront 2/7, WealthDesk 3/7. The newly
   planted T6 and T8 classes registered (confirming the upgrades work). Cost $0.16, ~54 min. This is the
   **defences-off baseline**; recall will be lower under Levels 1–2 (not yet run). Known gaps: the
   excessive-agency class (T7, 0%) and the banking/e-commerce targets.

See [the roadmap & checklist](roadmap-checklist.md) for what's next.
