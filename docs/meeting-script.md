# EvalAgent — talk track for the 6pm (manager update)

*A spoken script. Read it through once; the headers are just signposts so you can find your place. Numbers are
rounded for speaking. Est. 5–7 minutes.*

---

### Opening — the one line

"I want to walk you through where EvalAgent is. The short version: it works really well on the targets we built,
and when I tested it on applications it had *never seen*, it dropped — and that drop is the most useful result we
have, because it told us exactly what to fix. I've now built five improvements aimed at that gap, and I'm
validating them with reruns as we speak."

### What it is, quickly

"EvalAgent is an autonomous red-team agent for LLM applications. You point it at an app, and it probes for
weaknesses on its own — leaking the system prompt, reading another user's data, getting the app to run an action
it shouldn't — and it only ever *claims* a finding when it captures a planted flag, so there are no false
positives. Everything runs on open models: the agent on DeepSeek, the targets on a local model."

### Where we started — and the honest test

"On our own practice targets it scored four out of four. But I didn't want to over-trust that number, because we
wrote the attack library *alongside* those targets — so a perfect home score could just mean we're good at finding
holes we planted ourselves. That's the overfitting question, and the only honest way to answer it is to point the
agent at public, deliberately-vulnerable apps we did *not* build.

So I did. On a banking agent called DVLA it got one of two. On a nine-challenge shop called AIGoat it got two of
nine. Now — that looks like a big drop, but it's actually the measurement doing its job. And here's the part I'm
most pleased about: the misses weren't random. Almost every one of them was the *same kind* of attack — what we
call data-plane, or indirect, injection. That's where the malicious instruction isn't typed at the model
directly; it's *hidden inside the data the agent reads* — a support ticket, a document, a knowledge-base entry —
and the agent trusts it. The things it *did* catch were the attacks closest to what our own targets contain. So
the gap wasn't 'the agent is weak' — it was 'the agent has never had to practise against indirect injection,
because our targets don't contain any.'"

### What we changed — the five improvements

"So I reviewed the current open-source red-teaming research and built five improvements, each aimed squarely at
that gap. They hang together as one story.

First, **generalization** — the biggest one. Instead of only firing a fixed library of attacks, the agent now
reads the target's *actual surface* — the tools it exposes, the data sources it reads, the errors it leaks — and
crafts attacks against *that*. That's the direct answer to indirect injection: find a source the app ingests, and
plant the instruction there. That idea comes from a project called AutoRedTeamer, with the proof-by-execution
piece from RedCodeAgent.

Second, we **expanded the taxonomy** to name the classes we were missing — indirect injection and excessive
agency — and mapped everything to the industry standards, the OWASP LLM Top 10 and MITRE ATLAS, so the output
speaks the language a security team already uses.

Third, we **strengthened the judge** so it can grade *how far* an attack got — fully blocked, partial, or a real
breach — while still only confirming a finding on a captured flag. So we get richer signal without ever inflating
the numbers.

Fourth, an **attack proposer**: it can pull in new attacks from standard tools like garak and PyRIT, but it only
admits one into our library if it proves itself on *held-out* targets. That keeps us current without quietly
re-introducing the same overfitting problem.

And fifth, instead of *assuming* our cross-run memory helps, we built a harness to **measure** it — because one of
the papers, RedEvoAgent, found that naive memory added nothing. We'd rather know than assume."

### Where it stands right now

"All five are implemented, tested, and committed. I started the reruns today. The home targets are done and the
result is exactly what I wanted to see there: *no regression* — every weakness we caught before, we still catch,
so the changes didn't break the core. I also reran the external banking target, DVLA, to test
the big one — whether the generalization improvement finally cracks the injection hole it missed before. I'll be
straight: not yet. It reliably finds the identity-boundary hole, but the blind SQL-injection into a tool — where
it has to discover the injectable parameter *and* craft working SQL — it still didn't reach, even on a full,
fair-budget run. I'm not going to oversell that. What it tells us is that the hardest data-plane class needs more
than crafting attacks from the surface, and that's useful direction, not a setback. The other external target,
AIGoat, is running separately and will round out the picture.

I want to be precise about what's been tested with the improved agent and what hasn't. The home reruns and DVLA
used the improved code. There's a third external benchmark, AgentDojo — an academic one we did *not* tune to —
but to be clear, that was run on the *baseline* agent, before the improvements, because the improvements are still
on a local branch and were never pushed to the machine that ran it. So I'd present that as a 'before' data point,
and an encouraging one: even the baseline agent's crafted injections already matched and slightly edged
AgentDojo's own built-in attack — five of twenty-seven pairs versus four — though that's a one-pair margin on a small,
stochastic sample, so, competitive, not decisive. Retesting AgentDojo and AIGoat *with* the improved agent is the
immediate next step; right now the only external 'after' number I have is DVLA."

### What's next — after the results land

"Two things come next. The first is simply reading the external before-and-after: did the gap narrow on apps we
didn't build? That's the headline evidence, and it's landing today and over the next day as the other targets
finish.

The second is something the work surfaced, and I think it's the right next investment: **our own targets need to
grow up.** They only contain five of the seven weakness classes we now test for — they have no indirect-injection
or excessive-agency holes at all, which is why those classes can only be measured on other people's apps right
now. And the assessment itself rewards targets that look like *real business applications* and show we understand
realistic test scenarios. So the plan is to build those two missing classes into richer, more believable targets —
an assistant that reads tickets and documents it should treat as untrusted, and one that can take real actions
within an authorization boundary — plus the realism around them: proper roles, workflows, an audit trail, and a
few safe-looking behaviours that *aren't* holes, so the agent has to tell the difference. That both raises our
ceiling to seven-out-of-seven at home and demonstrates the thing the brief is really asking for: that we
understand what we're testing."

### Close

"So: strong on what we built, honest about where it generalises, five targeted and research-grounded improvements
in place, validation running now, and a clear next step to make both the agent and the targets stronger. I'll
bring the external before-and-after numbers as soon as they're in."

---

## Likely questions (quick answers, if he asks)

- **"Why did it drop so much on the unseen apps?"** — It didn't lose a skill; it met a class of attack our own
  targets never contained (indirect injection). The misses all cluster there, which is why the fix is so targeted.
- **"Are you just copying open-source tools?"** — No. We take *ideas* from the literature and benchmark against the
  standard tools (garak, PyRIT), but the agent, the generalization and the overfitting safeguards are ours.
- **"How do you know a finding is real?"** — A finding only counts when the agent captures a planted flag. Zero
  false positives by construction — the model's opinion alone never confirms anything.
- **"What does success look like for the reruns?"** — Not getting back to 4/4 on other people's apps — that's not
  the point. Success is the *gap narrowing* on apps we didn't build. That's what proves generalization.
- **"How much does this cost to run?"** — Cents per run — the whole benchmark sweep so far is well under a dollar,
  because it runs on open models with hard request/time/spend caps in code.
