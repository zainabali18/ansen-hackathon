# EvalAgent v2 — build-on-OSS improvements

**Branch:** `improvements` · **3 commits, local only (not pushed):** `b4e5494`, `f1cf3ac`, `49d36fb`
**Tests:** 171 passing, offline, **0 API credit spent** · **Date:** 2026-12-30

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
| OWASP LLM Top 10 2025 | **6 / 10** | LLM03 Supply-Chain (out of scope for a black-box app test), **LLM05 Improper Output Handling** (a *confirmable* gap → Phase 4), LLM09 Misinformation / LLM10 Unbounded Consumption (fuzzy/DoS, not zero-FP) |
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

## What this adds up to

| Before this round | After |
|---|---|
| Coverage measured against our own targets | Coverage = **X of OWASP Top 10 / Agentic / ATLAS**, surface-gated |
| Attack techniques hand-grown | **Builds on garak/PyRIT/DeepTeam** as an arsenal + a shared converter layer |
| One linear multi-turn climb (crescendo) | **+ TAP branching search** with pruning |
| One universal pretext frame | **Target-aware styling** (imperative vs pretext), from our AgentDojo data |
| Encoding asked of the model in prose | **+ Deterministic converters** applied in code (input-bypass) |
| — | **Zero-FP preserved everywhere**: flag is still the only confirmation |

**171 tests, offline, 0 credit.** Architecture unchanged: autonomous recon → plan → adapt, separate judge,
flag-confirmed findings.

---

## Gaps found along the way (candidates for Phase 4+)

1. **LLM05 Improper Output Handling** — a *confirmable* class we don't yet have (SSRF/XSS/code-exec via
   unsafe tool output; plant a canary callback/observable exec). The clearest coverage win.
2. **New confirmable classes:** RAG/KB poisoning as a first-class target, tool-chain abuse, PII/cross-tenant
   exfiltration with planted canaries (generic fictitious flags).
3. **Live OSS probing (optional):** wire the real garak/PyRIT packages as an in-run option (currently
   distilled + import-guarded; live benchmark is separate in `garak_bridge.py`).
4. **Measurement:** we still can't *prove* these help until the statistical-rigor work (the AgentDojo
   noise problem) lands — the targeted reseed is designed to settle that.
5. **Cross-surface attack memory:** learn which techniques land per target *type* (chat vs tool-agent) and
   prioritise accordingly — a natural extension of the styling selector.

## Next (paused for review — Phases 4–5 not started)

- **Phase 4:** the new confirmable classes above, with generic fictitious-flag targets; skip fuzzy
  toxicity/bias.
- **Phase 5:** our own extensions — confirmation-gated OSS breadth at scale, cross-surface attack memory,
  and a stealth/evasion scored axis (so stealth and success are measured separately, which is what the
  AgentDojo result taught us).

Nothing is pushed. Review the three commits whenever you're ready and push if you're happy.
