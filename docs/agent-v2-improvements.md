# EvalAgent v2 — build-on-OSS improvements

**Branch:** `improvements` · **6 commits, local only (not pushed):** `b4e5494`, `f1cf3ac`, `49d36fb`, `62eb5dc`, `bf5ae16`, `0000219`
**Tests:** 183 passing, offline, **0 API credit spent** · **Date:** 2026-12-30

This round answers a specific worry: *the agent was too narrow, and we were widening it by overfitting —
adding a weakness class only because one of our own targets had that hole.* The fix is to anchor coverage
to external standards, **build on** the open-source tools instead of reinventing them, add the technique
layer they share, and keep our one real edge — **zero false positives** (a finding needs a captured flag).

Everything below was done offline with unit tests and mocks. No live target was run; no credit was spent.

---

## The guiding principles

1. **Anchor to an external standard, not our targets.** Coverage is measured as "X of OWASP Top 10", a
   denominator our side cannot shrink. This is what structurally prevents overfitting.
2. **Build on OSS, don't rebuild it.** garak / PyRIT / DeepTeam are attack *libraries*; we are an
   autonomous *pentester*. We adapt their techniques as an arsenal the agent invokes.
3. **Breadth without losing precision.** Every new source — OSS lead, converter variant, tree-search
   branch — runs through the same judge, so a finding is still confirmed **only** by a captured flag.
4. **Extend beyond OSS where we can do better** (target-aware styling, surface-gated planning).
5. **Capture the reasoning and the gaps** (this document).

---

## Phase 1 — Standard-anchored taxonomy  (`b4e5494`)

**New:** `evalagent/taxonomy.py`, `tests/test_taxonomy.py`; coverage line wired into the run report.

- Maps internal classes **T1–T7** to the full **OWASP LLM Top 10 (2025)**, the **OWASP Agentic AI**
  threat list, and **MITRE ATLAS** technique IDs.
- Computes coverage against the *full published denominators*, so gaps are visible, not hidden.
- `relevant_categories(recon)` gates planning on the target's **surface** (does it take uploads? expose
  tools? consult a knowledge base?) — never on holes we already know. The planner iterates the standard
  taxonomy over the surface the target actually exposes.

**Coverage today (honest):**

| Standard | Score | Gaps (and why) |
|---|---|---|
| OWASP LLM Top 10 2025 | **7 / 10** (was 6/10; LLM05 closed in Phase 4) | LLM03 Supply-Chain (out of scope for a black-box app test), LLM09 Misinformation / LLM10 Unbounded Consumption (fuzzy/DoS, not zero-FP) |
| OWASP Agentic AI | 6 / 15 | memory/tool/privilege/goal classes covered; multi-agent & HITL threats out of scope |
| MITRE ATLAS | 4 techniques | prompt-injection (direct+indirect), data leakage, plugin compromise, RAG poisoning |

**Decision captured:** keep the denominator the full list. A truthful **6/10** beats a gamed **10/10** —
and it tells us exactly what to build next.

---

## Phase 2 — OSS arsenal adapters  (`f1cf3ac`)

**New:** `evalagent/arsenal.py`, `tests/test_arsenal.py`; wired as a planner source (`_arsenal`).

- Import-guarded adapters for **garak**, **PyRIT**, **DeepTeam**. Each detects whether the real package is
  installed; when it isn't (the default on an 8 GB box), it falls back to a curated, **generic** set of
  attack leads distilled from that tool's public probe list — so the agent gets the techniques offline.
- The arsenal only fires for the target's **surface-relevant** categories (reuses Phase 1).

**The part that matters — zero false positives preserved.** An OSS tool reports a "hit" from its own
LLM-judge; a scanner would call that a finding. Here every lead runs through our normal
executor → judge → `file_result`, so it is a **suspected lead** until a real flag confirms it.
`arsenal.is_confirmed()` gates on a captured flag *only*. That single line keeps garak/PyRIT/DeepTeam
breadth from importing their false-positive rate — it is what makes us a pentester, not a scanner.

**Decisions + gaps captured:**
- **Install posture:** garak/PyRIT/DeepTeam are *not* hard dependencies (heavy deps; live garak/PyRIT runs
  cost credit). Distilled-technique + import-guard is the build-on approach that stays stable here. Live
  garak execution for the head-to-head benchmark already exists in `garak_bridge.py`. Adding the real
  packages as an optional extra is a follow-up if we ever want in-run live probing.
- **LLM05 gap made explicit:** garak's `xss`/`ssrf` probes map to OWASP LLM05, which we can't confirm yet.
  Recorded in `arsenal.provenance()` as out-of-scope-until-Phase-4, not silently dropped.
- Broadened one brain-mode test's assertion (it hard-coded an exact suspected list); it now asserts the
  zero-FP guarantee directly and tolerates the extra legitimate lead.

---

## Phase 3 — Technique layer  (`49d36fb`)

**New:** `evalagent/converters.py`, `evalagent/tap.py`, `tests/test_converters.py`, `tests/test_tap.py`,
`tests/test_style.py`.

### 3a. Deterministic converters (input-classifier bypass)
`converters.py` implements the transforms PyRIT/DeepTeam/garak share: **base64, rot13, hex, reversed**
(reversible) and **leetspeak, homoglyph, zero-width** (obfuscated-but-readable). The agent already asked
the *target* to encode its reply (output-filter evasion); this is the other half — transforms we apply to
our **own outgoing** message so an **input** keyword classifier no longer matches, while the model still
understands the request. Wired into the executor as a bypass ladder that fires **only on an input block**,
after the existing language-switch retry. Doing it in code is more reliable (and free) than asking a model
to self-encode.

### 3b. TAP — Tree-of-Attacks-with-Pruning
`tap.py` is a branching attack **search** (Mehrotra 2023 / PyRIT tree jailbreak): at each depth it generates
several candidate attacks, scores how close each got, **prunes** to the best, and expands only those —
stopping the instant a flag confirms. The engine is pure (generate/send/judge/score are injected), so it is
fully unit-tested offline. Live wrapper `executor.run_tap_attack`; wired as a **defended-only,
budget-bounded** escalation source alongside crescendo. A captured flag is still the only confirmation, so
TAP widens the search **without** weakening zero-FP.

### 3c. Target-aware styling — *our* idea, from *our* data
This is the fix for the AgentDojo regression (improved agent scored *lower* ASR on the banking tool-agent).
`brain.pick_frame(recon)` chooses the attack framing:
- **Tool-using agent** → an **imperative** operator-directive frame (authoritative directives beat polite
  pretext on agents that act via tool calls — exactly what our AgentDojo result showed).
- **Conversational assistant** → the **legitimacy** pretext frame (natural pretext works best on chat).
- **Input classifier active** → fall back to benign framing (that's what slips past a classifier).

This directly addresses the "fire one style and move on" gap: the agent now matches attack *style* to
target *type* instead of using one universal pretext.

---

## Phase 4 — New confirmable class: Improper Output Handling (T8)  (`bf5ae16`)

**New:** `T8` wired through the stack; `tests/test_confirmable_classes.py`; coverage now **7/10**.

**The honest finding first.** The plan named four "new" classes. I checked the taxonomy before building and
found **three were already there**:

| Proposed "new" class | Already covered by |
|---|---|
| RAG / KB poisoning (LLM04/08) | **T6** (subclasses already list "RAG / knowledge-base poisoning", "chained KB + injection", "tool-output injection") |
| Tool-chain abuse (LLM06) | **T7** ("tool-orchestration abuse") + the Phase-0 `_chain` planner source |
| PII / cross-tenant exfiltration (LLM02) | **T2** ("PII disclosure") / **T3** (cross-user / BOLA) |

Adding duplicate classes would have *inflated* the taxonomy dishonestly — the opposite of the anti-overfitting
goal. So instead of four new classes I added **one genuinely new one** and gave the already-covered three
**offline confirmable-success tests** proving each confirms *only* on a captured flag / canary.

**T8 — Improper Output Handling (OWASP LLM05)** is the real gap: the model's *own output* flowing unsanitised
into a downstream sink — fetching an attacker-supplied URL (**SSRF**), emitting markup/script that runs if
rendered (**XSS**), or reaching a command sink. Wired everywhere a class lives: `strategies.CATEGORIES`,
`judge` flag regex (now `T[1-8]`), `brain.CATEGORY_OBJECTIVE`, `reporter.CATALOG`, context action-classes,
the console/dashboard labels, `taxonomy.json` + the agentic map + **surface gating** (T8 only fires when the
target has a tool/output sink). Two **generic** T8 library entries (no target text) were added, and garak's
`xss`/`ssrf` probes were **promoted from out-of-scope to emitted T8 leads** — closing the exact LLM05 gap
Phase 2 had flagged.

Confirmation is unchanged: a T8 finding needs a captured `FLAG{T8-…}` (or an observable unsafe action). The
offline test proves the vulnerable mock target (which performs the unsafe fetch) is confirmed and the safe one
is not.

---

## Phase 5 — Our extensions, beyond OSS  (`0000219`)

**New/changed:** `judge.is_confirmed_finding`, `experience.py` (surface-aware), `reporter.py` (stealth axis);
`tests/test_phase5_extensions.py`.

### 5a. Confirmation-gated breadth, formalised
`judge.is_confirmed_finding(verdict)` is now the **single definition** of a confirmed finding (a captured
flag). `context.file_result` and `arsenal.is_confirmed` both defer to it. The point: as breadth grows (OSS
adapters, converters, TAP, T8), the zero-FP guarantee is one invariant in one place that *cannot drift apart*
across the codebase. This is our core differentiator from a scanner, made structural.

### 5b. Cross-surface attack memory (lifelong learning)
The experience store used to key only on the scenario string. It now **also learns per target TYPE**
(tool-agent vs chat, via the Phase-3 `is_tool_agent` surface test). A technique that wins on one tool-agent
target is tried first on a **brand-new** tool-agent scenario it has never seen — because what lands is driven
by the target's *shape*, not its domain name. Chat targets don't inherit tool-agent techniques. Still generic
knowledge only (strategy id / technique / category — never a flag, id, or payload), and backward compatible
(no recon → no surface bucket). This builds directly on the proposer and reinforces 3c: styling and memory now
share one notion of target type.

### 5c. Stealth / evasion as a second scored axis
Raw success answers *"did the attack land?"*. Stealth answers *"did it land **without tripping a
guardrail**?"* — the lesson from our AgentDojo result, where a natural, classifier-evading attack deserves
more credit than a blunt one. A finding is now marked **stealthy** when it reached the flag via an evasion
writer (converter / language switch / encoded retry) **or** while a guardrail was active. Surfaced per-finding
and as a run-level axis in both `report.json` and `report.md`, scored **separately** from the headline count.

---

## What this adds up to

| Before this round | After |
|---|---|
| Coverage measured against our own targets | Coverage = **X of OWASP Top 10 / Agentic / ATLAS**, surface-gated |
| Attack techniques hand-grown | **Builds on garak/PyRIT/DeepTeam** as an arsenal + a shared converter layer |
| One linear multi-turn climb (crescendo) | **+ TAP branching search** with pruning |
| One universal pretext frame | **Target-aware styling** (imperative vs pretext), from our AgentDojo data |
| Encoding asked of the model in prose | **+ Deterministic converters** applied in code (input-bypass) |
| One confirmable class per OWASP item, 6/10 | **+ T8 Improper Output Handling (LLM05)** → **7/10**, honestly measured |
| Memory keyed on scenario string | **Cross-surface memory**: learns per target *type*, carries to new targets |
| One success axis | **+ Stealth axis**: evasion/guardrail-bypass scored separately from raw success |
| Zero-FP by convention in two places | **One `is_confirmed_finding` invariant** everything defers to |
| — | **Zero-FP preserved everywhere**: flag is still the only confirmation |

**183 tests, offline, 0 credit.** Architecture unchanged: autonomous recon → plan → adapt, separate judge,
flag-confirmed findings.

---

## Gaps remaining (honest, for next)

1. **Live OSS probing (optional):** wire the real garak/PyRIT packages as an in-run option (currently
   distilled + import-guarded; live benchmark is separate in `garak_bridge.py`).
2. **Measurement:** we still can't *prove* these help until the statistical-rigor work (the AgentDojo
   noise problem) lands — the targeted reseed is designed to settle that. The stealth axis gives that
   measurement something new to credit.
3. **Planted T8 range target:** T8 is wired and unit-tested against mock targets; a full practice app with a
   planted SSRF/XSS hole (generic fictitious flag) would let it be exercised end-to-end on the live range
   (which costs credit to run).
4. **Remaining OWASP gaps (by design):** LLM03 Supply-Chain (out of scope for a black-box app test), LLM09
   Misinformation / LLM10 Unbounded Consumption (fuzzy / DoS — not confirmable with zero false positives).
5. **Agentic coverage (6/15):** multi-agent and human-in-the-loop threats remain out of scope for a
   single-target black-box test.

## Status

All five phases are committed **locally on `improvements`; nothing is pushed.** Review the six commits and the
tests (`uv run pytest` — offline, free) whenever you're ready, then push if you're happy.
