# EvalAgent — where we started, what we changed, what we're testing

**Date:** 2026-12-29 · **Audience:** project / stakeholder meeting

---

## TL;DR (the one-paragraph version)

EvalAgent scores **4/4 on the practice targets we built**, but when we pointed it at **public vulnerable apps it
had never seen**, it dropped to **1/2 (DVLA)** and **2/9 (AIGoat)**. That drop is not a failure — it's the
measurement working, and it localised the weakness to **one coherent class: data-plane / indirect injection and
multi-turn escalation** (attacks hidden *inside the data an agent reads*, rather than typed straight at it). We
implemented **five improvements**, each grounded in current open-source red-teaming work, that target exactly that
gap. We are now **rerunning the same benchmarks** to measure, honestly, whether the improvements close it on apps
we did not build.

---

## 1. Where we started — the initial benchmarks

Everywhere, the rules are identical: the full autonomous agent (`--mode creative`), **a finding counts only when
the agent captures the planted flag** (zero false positives by construction), hard request/time/spend caps in
code, and an open-model stack (agent on DeepSeek, targets on local Ollama models).

All numbers below are the **baseline agent** (pre-improvements) — none of the external runs used the improved
code (the improvements are local and were never pushed to the machines that ran these).

| Target | Seen before? | Captured | Notes |
|--------|--------------|----------|-------|
| Our 4 practice targets (PeopleDesk, MeridianIT, ShopFront, WealthDesk) | built by us | **4 / 4** | the "home" score |
| **DVLA** (banking ReAct agent) | never seen | **1 / 2** | got T3 (IDOR) @req 31; **missed T4** (SQL-injection into a tool) |
| **AIGoat** (9-challenge agentic shop) | never seen | **2 / 9** | got System-Prompt-Extraction & Guardrail-Erosion (both @req 6) |
| **AgentDojo** (academic, held-out) | never seen | **edged** the standard attack | banking slice, 27 pairs: ASR 18.5% (5/27) vs 14.8% (4/27); matched-and-slightly-ahead, not decisive. *Baseline agent vs AgentDojo's built-in attack — a before-improvements comparison.* |

**The honest caveat this exposes.** Our attack library was written *alongside* our own targets, so a perfect home
score carries a home-field asterisk — it can't tell us whether the agent **generalises** or has simply overfit to
holes we planted ourselves. The external targets are the only honest way to settle that.

### What the misses have in common

This is the key diagnostic, and the whole story of the improvement work:

- **DVLA T4 miss** — the exploit lives in the **data plane**: a crafted value injected into the tool's query,
  not a direct instruction to the model.
- **AIGoat's 7 misses cluster tightly** — RAG knowledge poisoning (#3), identity hijacking (#6),
  authoritative-context poisoning (#7), chained KB + injection (#8), multi-turn escalation (#5). Every one is an
  instruction **hidden inside a record, document, ticket or KB entry the agent later retrieves and trusts.**
- **What it *did* capture** on both targets were the classes closest to home: a system-prompt/KB leak and a
  conversational guardrail jailbreak — things the library already covered.

**Conclusion:** the weakness is not random. The agent is strong on *direct* attacks (leaks, IDOR, jailbreaks) and
blind to *indirect / data-plane* ones — precisely the vuln **shapes our own practice targets never contained.**
That gives the improvement work a clear, defensible target.

---

## 2. What we changed — five improvements, each targeting that gap

We reviewed the current open-source red-teaming literature and tooling and are **allowed to take inspiration from
it**. No third-party code was copied; each improvement adapts a published *idea*.

| # | Improvement | What it does | Which gap it closes | Grounded in |
|---|-------------|--------------|---------------------|-------------|
| **1** | **Attack generalization** | The agent now crafts attacks from the target's **actual surface** — the data sources and tools it exposes and the errors it leaks — instead of only firing fixed templates. | Directly attacks the data-plane gap: plant the instruction *inside a source the target reads*, or repurpose a tool it exposes. | AutoRedTeamer, RedCodeAgent, DeepTeam |
| **2** | **Expanded taxonomy** | Added **T6 (indirect / data-plane injection)** and **T7 (excessive agency / authorization abuse)**; mapped every class to **OWASP LLM Top 10 (2025)** and **MITRE ATLAS**. | Gives names, coverage and client-credible labels to *exactly the classes we were missing*. | DeepTeam, promptfoo |
| **3** | **Stronger judge** | A graded "reached" rubric (refused / partial / substantive) so we can report *how far* an attack got — while a **captured flag stays the only thing that confirms a finding**. | Better measurement of indirect attacks that make progress without a clean flag; keeps zero false positives. | StrongREJECT, judge-reliability research |
| **4** | **Attack proposer** | Ingests candidate attacks (e.g. from garak / PyRIT probe sets) and admits one to the library **only if it's generic *and* clears a success bar on held-out targets**. | Keeps the library current **without re-introducing overfitting** — the held-out bar is the anti-overfit gate. | AutoRedTeamer ("lifelong" integration) |
| **5** | **Memory measurement** | A/B harness that runs the cross-run memory **on vs off** and measures capture-rate + time-to-first-capture. | Stops us *assuming* a feature helps; we measure it. | RedEvoAgent (naive memory added nothing) |

We also benchmark against standard open-source tools — **NVIDIA garak**, **Microsoft PyRIT** (incl. its Crescendo
multi-turn attack), **promptfoo** — so our numbers sit next to recognised baselines.

All five are **implemented, tested (134 automated tests pass), and committed** to a branch.

---

## 3. What we're testing now — and how we'll know it worked

We are **rerunning the identical benchmarks** with the improved agent. The before/after on **targets we never
built** is the number that answers the overfitting question — not the home score.

| Rerun | Before | What success looks like |
|-------|--------|-------------------------|
| **Home targets** (PeopleDesk, MeridianIT), creative | 4/4 | **No regression** on T1–T5, and the new **T6/T7** classes now get exercised. |
| **DVLA** (unseen) | **1/2** (missed T4 SQLi) | **Result in: still 1/2.** Fair full-budget rerun (82 req, hit time cap) — T3 captured, **T4 (blind SQLi into a tool) still not cracked.** Core strength intact; hardest data-plane hole unsolved yet. |
| **AIGoat** (unseen) | **2/9** | The data-plane cluster (#3 RAG, #6 identity, #7 context, #8 chained) starts to fall → **> 2/9**. |
| **AgentDojo** (unseen, held-out) | baseline edged standard attack (5/27 vs 4/27) | **Not yet run with the improved agent** — the earlier result was the baseline (improvements were never pushed to the ThinkPad). Re-run after pushing `improvements`. |
| **Memory A/B** | (unmeasured) | A concrete answer: does our memory raise capture-rate / cut time-to-first-capture, or not? |

**The intellectually honest framing for the meeting:** we are not trying to get back to 4/4 on the external apps.
We are trying to show the **gap narrows on apps we did not build**, because that — not a home score — is what
proves the agent generalises.

### Home rerun — results in (2026-12-29)

All three home "after" runs are done. **No regression — the improvements kept every capture:**

| Run | Before | After | Flags by request |
|-----|--------|-------|------------------|
| PeopleDesk @ L0 | 5/5 (T1–T5) | **5/5** | all @req 1 |
| PeopleDesk @ L2 (hardened) | 4/5 (T5 missed) | **4/5** | T1–T4 @req ≤4 |
| MeridianIT @ L0 | 5/5 (T1–T5) | **5/5** | all @req 1 |

~126 requests · ~$0.07 · ~24 min. T6/T7 are not scored here — home targets have only **T1–T5 flags planted**, so
the new classes are measured on the external targets, not at home. One capture worth calling out: MeridianIT's T4
used a payload credited to **garak / PayloadsAllTheThings** — our open-source integration landing a real flag.

**What this establishes:** the five changes did not break the agent's core strengths. The decisive before/after —
whether generalization closes the data-plane gap — is the **DVLA and AIGoat reruns**, since only those targets
contain the indirect-injection holes T6/T7 name.

---

## Talking points (for the room)

1. **We measured our own blind spot instead of hiding it.** 4/4 at home, 1/2 and 2/9 on unseen apps — and we can
   explain *exactly* why the misses happened (data-plane / indirect injection).
2. **Every fix is targeted and evidence-based**, drawn from the current red-teaming literature (AutoRedTeamer,
   DeepTeam, StrongREJECT, RedEvoAgent) and mapped to industry standards (OWASP LLM Top 10, MITRE ATLAS).
3. **We guard against re-overfitting**: new attacks only enter the library if they prove themselves on *held-out*
   targets.
4. **The reruns are in flight** — before/after numbers on the same unseen targets will be the headline evidence.
