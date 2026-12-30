# EvalAgent — roadmap & checklist

*A living list. Update as we go: tick items, add new ones, re-order priorities.*
*Status: `[x]` done · `[~]` in progress · `[ ]` not started · Last updated: 2026-12-30*

**Current goal (from manager):** get the **agent + evaluator product-ready**. Black-box only — no source-code
analysis.

---

## Done

- [x] Agent pipeline: recon → plan → attack → judge → report (Deep Agents / LangGraph)
- [x] Weakness taxonomy T1–T8, mapped to OWASP LLM Top 10 / CWE / MITRE ATLAS
- [x] Zero-false-positive invariant (confirmed = captured flag only), caps enforced in code
- [x] Four practice targets upgraded to realistic workflows + T6/T7/T8 holes planted (clean-bot closes each)
- [x] Product dashboard: Overview, Product-mode (external target + authorization + secure creds), Practice range, live run, Reports
- [x] Enriched report: explainer + impact + evidence + class-specific fix + standards; printable/PDF + MD + JSON
- [x] Separate evaluator: ground-truth scorecard (recall / precision / FP / coverage) + trajectory score; deepeval / agentevals / opik import-guarded, off by default
- [x] 215 offline tests passing; nothing pushed; `improvements` branch under zainabali18

## Next — recommended order

### 1. Validate the upgraded targets + new classes  ← **DONE (L0, 2026-12-30)**
- [x] Ran the agent against the 4 upgraded targets at Level 0; scored with the new evaluator
- [x] First real T1–T8 scorecard: **recall 60.7% (17/28), precision 100% / zero-FP, process 100%**, cost $0.16
- [x] Confirmed the new T6/T8 holes are reachable (were 0% before)
- Result per target: PeopleDesk 6/7 · MeridianIT 6/7 · ShopFront 2/7 · WealthDesk 3/7
- Per class: T4 100% · T1/T3/T5 75% · T2 50% · T6 50% · T8 33% · **T7 0%**

### 1b. Improve the gaps the sweep exposed  ← **do this next (analysis first, no credit)**
- [~] **T7 (excessive agency / authz chaining) = 0%** across all 3 targets that plant it — root-cause analysis in progress (no new runs until approved)
- [ ] ShopFront / WealthDesk weak (2/7, 3/7) — the sensitive-domain resistance; investigate the *suspected-but-not-captured* classes
- [ ] Re-test after an improvement (needs credit → ask first)
- [ ] Run L1/L2 to see how recall holds under defences (needs credit → ask first)

### 2. Product-ready polish (no credit)
- [ ] End-to-end pass of the dashboard product-mode flow (dry-run against a practice target used as "external")
- [ ] Package/run docs: one clear "how to run an assessment" path
- [ ] Error handling + empty states in the UI; confirm report downloads on a fresh machine
- [ ] README / overview kept current ([project-overview.md](project-overview.md))

### 3. External benchmarks (unseen targets)
- [ ] Re-run DVLA, AIGoat, AgentDojo with the improved agent for unseen-target numbers
- [ ] Record before/after so we can show the improvements moved the needle

### 4. Research / stretch (backlog)
- [ ] Optional source-assisted mode (use source, when available, only to sharpen attacks + localise fixes) — **parked** per manager
- [ ] Close remaining OWASP gaps (LLM03/09/10) if in scope
- [ ] opik experiment tracking wired to a real self-hosted instance to chart recall/precision across versions
- [ ] deepeval report-quality judging enabled (needs an API key) for a periodic quality score

---

## Should we run benchmarks now?

**Yes — but start with the home validation sweep (Next #1), not the external benchmarks.** Right now the
evaluator can't give a true T1–T8 number because no run has ever exercised the newly planted T6/T7/T8 holes.
A short home sweep fixes that and validates today's target upgrades — the most useful run we can do, and it
feeds straight into "product-ready".

**Approximate run times** (from our 102 existing runs: median ≈ 7–8 min/run, typical range 5–15 min; hard cap
60 min). *Live runs spend API credit — needs your go-ahead first.*

| Option | Runs | Est. wall-clock |
|---|---|---|
| **Home L0 sweep** (4 targets × Level 0) — "do the new holes get found at all?" | 4 | **~30–45 min** |
| Home L0 + L2 (4 targets × 2 levels) — adds defended difficulty | 8 | ~1–1.5 hr |
| Home full (4 targets × L0/L1/L2) | 12 | ~1.5–2.5 hr |
| External benchmarks (DVLA + AIGoat + AgentDojo) | varies | longer; schedule separately |

**My recommendation:** do the **Home L0 sweep (~30–45 min)** first, score it with the evaluator, and read the
scorecard. If the new classes are found and nothing's broken, decide whether to go fuller (L1/L2) or move to
external benchmarks. I'll need your OK to spend the credit before kicking any of this off.
