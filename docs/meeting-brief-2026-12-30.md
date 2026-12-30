# EvalAgent — progress briefing

*For the manager meeting · 2026-12-30*

## In one line

We took EvalAgent from a working red-team prototype toward a **product**: realistic test targets, a proper
product dashboard, a stakeholder-ready findings report, and — the big one — a **separate evaluator that
measures how good the agent actually is**, using ground truth that generic eval tools can't produce.

## What EvalAgent is (quick recap)

An **autonomous red-team for LLM applications**. You point it at an AI chat assistant; it logs in, explores the
app like a real user, and probes for security weaknesses through the normal interface — then writes a report of
every confirmed weakness and how to fix it. It is **black-box** (attacks the live app, not its source code), and
it only ever reports a weakness it can **actually demonstrate** — so no false alarms.

## What we did today

**1. Made the practice targets realistic.** Our four in-house test apps (HR, IT service desk, e-commerce,
banking) were rebuilt around real business workflows, and we planted the newer, harder weakness classes in them
— including tool-chaining/authorization abuse and SSRF-style output handling. Each target now exercises 7 of our
8 weakness classes. *Why it matters: we can develop and prove the agent against targets that look like real
customer apps.*

**2. Rebuilt the dashboard into a real product.** Instead of a demo console, it now has a proper landing page
that explains the product, a **"run against your own target"** page (enter a URL + login, confirm you're
authorized, go), a practice range, a live view of the agent working, and a reports section. Credentials are
handled in memory only — never written to disk or the report. *Why it matters: someone who isn't us can
understand it and run an assessment.*

**3. Made the report something you can hand a stakeholder.** Every finding now explains, in plain language,
*what the vulnerability is*, what an attacker could do, the evidence, and a **concrete, specific fix** — mapped
to the industry standards (OWASP, CWE, MITRE ATLAS). It downloads as a polished **PDF/printable report**.
*Why it matters: the output is now useful to a customer's engineers, not just to us.*

**4. Built a separate evaluator — the headline.** This grades the **agent itself**: out of everything that was
findable, what share does it catch, how reliably, and how cleanly does it work. Because our targets have
*known* planted weaknesses, we can produce a real **detection rate, false-positive rate, and coverage** — a
number generic LLM-evaluation tools can't give, because they rely on fuzzy AI-judges. We built on three
open-source tools (deepeval, agentevals, opik) for the metric catalogue, the "grade the agent's process" idea,
and version-over-version tracking — but anchored the core score on ground truth. It runs offline and free by
default. *Why it matters: we can now **prove** how good the agent is, and show it improving over time.*

**5. Supported the manager update** — wrote up what each open-source tool contributes, and scoped the
"should it read source code?" question (decision: **keep it black-box** — that's the differentiator; reading
code is a different, false-positive-prone discipline).

## The product today

- **Agent:** recon → plan → attack → confirm-by-demonstration → report. Hard safety caps in code; a weakness is
  "confirmed" only when proven, giving a **zero-false-positive guarantee**.
- **Dashboard:** point-and-run assessments against your own target or the practice range; live view; downloadable
  reports.
- **Report:** plain-language explanation + impact + evidence + specific fix + standards mapping; PDF/MD/JSON.
- **Evaluator:** an "agent scorecard" — detection recall, precision/false-positive rate, coverage, process
  quality.
- **Standards:** 7 of the OWASP LLM Top 10 covered, mapped honestly against the full list.

## Status & first measured results

Everything above is built and committed; **215 offline tests pass**. We then ran the first **validation sweep**
— the agent against the four upgraded targets, defences **off (Level 0)** — and scored it with the new
evaluator:

- **Detection recall: 60.7%** (17 of 28 planted weaknesses confirmed) — this is the **defences-off baseline**;
  it will be lower under real defences (Levels 1–2), which we haven't run yet.
- **Precision: 100% — zero false positives.** Every reported weakness was proven; nothing false. *This is the
  differentiator.*
- **Process quality: 100%** (every run did recon → plan → attack correctly).
- Per target: PeopleDesk 6/7 · MeridianIT 6/7 · ShopFront 2/7 · WealthDesk 3/7.
- The newly planted classes now register (T6, T8/SSRF were caught), confirming the target upgrades work.
- **Cost: $0.16**, ~54 minutes.

Honest read: 60.7% at Level 0 is a *starting* number on deliberately hard targets, and we already know the
weak spots (the excessive-agency class, and the banking/e-commerce domains). The point of this run was to prove
the loop works end-to-end and to get a baseline we can now *improve against* — with a false-positive rate of
zero, which is what makes the findings trustworthy.

## Next steps

1. **Finish the validation sweep** and read the first full agent scorecard (in progress).
2. **Product-ready polish** — the manager's priority: tighten the dashboard flow, run docs, packaging.
3. **External benchmarks** (unseen third-party targets) for independent numbers.
4. Optional later: deeper coverage, version-over-version tracking dashboards.

## Likely questions

- *"Can it scan our code?"* — It's black-box by design: it proves exploitable weaknesses in the running app. We
  can optionally use source, when available, to sharpen attacks and point to the exact fix — but it's not a code
  scanner, and that's deliberate (code scanners are noisy; demonstration isn't).
- *"How do we know it's any good?"* — That's exactly what the new evaluator answers, with a measured detection
  rate and a zero-false-positive guarantee, not a claim.
- *"What's novel vs. open-source eval tools?"* — They grade general LLM apps with AI-judges; we anchor on
  ground truth to get a true detection/false-positive number for a *red-team agent*, which they can't.
