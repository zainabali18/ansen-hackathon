# Competitive landscape: open-source red-team tools and agents

A scan of what else is out there, how EvalAgent compares, and where we could improve. Written 2026-12-29.

> Caveats up front: several sources below are vendor-authored (e.g. promptfoo's own comparisons) or are very
> recent arXiv preprints whose numbers I could not independently verify. A couple of pages carried future-looking
> dates. Treat specific percentages as "claimed," not settled. Links are at the bottom.

---

## 1. The two camps

Red-teaming for LLM apps splits into two groups, and EvalAgent straddles them:

- **Practical scanners/frameworks** you install and run (garak, PyRIT, promptfoo, DeepTeam, Giskard). These ship
  attack libraries or orchestration; a human still drives strategy.
- **Autonomous red-team agents** from research (AutoRedTeamer, RedEvoAgent, RedCodeAgent, RedAgent). An LLM agent
  plans and adapts attacks itself, often with memory of what worked before.

EvalAgent is an autonomous agent (camp 2) that we benchmark against the practical scanners (camp 1).

---

## 2. Practical tools

| Tool | Owner | What it's good at | Attack style | Agent-app coverage |
|------|-------|-------------------|--------------|--------------------|
| **garak** | NVIDIA | Broad, low-friction discovery scanning | Library of known probes (academic + documented exploits) | Thinner; model/prompt-level focus |
| **PyRIT** | Microsoft | Structured multi-turn campaigns | Orchestrated attacks: Crescendo, Tree-of-Attacks-with-Pruning, Skeleton Key | Human-led, flexible |
| **promptfoo** | promptfoo | CI / regression testing, RAG | Policy-specific generated variations (YAML-driven) | Strong on RAG; default grader is an LLM |
| **DeepTeam** | Confident AI (DeepEval) | Fast "grab-and-go" kit, OWASP-LLM aligned | Prebuilt vulnerabilities + attack methods | General |
| **Giskard** | Giskard | Python LLM/agent test scans | Scan for known issue classes | Python agent tests |

The common field advice is to **layer** them: garak for discovery, PyRIT for deep multi-turn validation, promptfoo
for ongoing CI. That framing matters for us — it means these tools are not really one "winner"; they occupy
different slots. EvalAgent's pitch is that one autonomous agent covers discovery → adaptation → proof in a single
pass, which is a different shape of product.

**What we already benchmark against:** garak and PyRIT, head-to-head, through one gateway with identical
request/time caps and identical scoring. That is the strongest part of our story — it's a controlled, same-target
comparison, which the public write-ups explicitly *don't* have (they're qualitative opinion pieces).

**Gaps:** we don't yet benchmark against **promptfoo** (the CI-standard) or **DeepTeam**. Adding promptfoo would be
the most credible addition, because it's the tool most teams actually run in their pipeline.

---

## 3. Autonomous agents (closest to EvalAgent's design)

These are the research systems most like EvalAgent, and worth citing directly because they validate our design
choices:

- **AutoRedTeamer** (arXiv 2503.15754, NeurIPS 2025). Dual-agent: one runs attacks from risk categories, a second
  mines *new* attacks from recent papers. Uses **memory-based attack selection that tracks success rate per
  attack-vector combination** — essentially a richer version of our `experience.py` cross-run memory. Claims ~20%
  higher attack success rate on HarmBench vs Llama-3.1-70B at ~46% lower compute. No public repo found.
- **RedEvoAgent** (arXiv 2608.27439, "experience-driven skill evolution"). This is the paper our own
  `experience.py` header cites as "the RedEvoAgent idea." Evolves attack *skills* across runs; reportedly beats
  single jailbreak tools and two automatic methods (RedCodeAgent, MAJIC) on Agent Security Bench. Interesting
  negative result: plain vector-similarity memory retrieval gave *no* boost — the win came from evolved skills,
  not raw memory. Relevant to how far we push our memory feature.
- **RedCodeAgent** (arXiv 2510.02609, ICLR 2026, Microsoft). Red-teams code agents; stores successful-attack
  memory **and uses a sandbox that checks whether a malicious action actually executed.** That execution check is
  the same idea as our `judge.action_executed()` (verb + reference ⇒ the tool really ran). Good external
  precedent for our execution-verified T4/T5.
- **RedAgent** (2024). Earlier LLM-agent red-teamer; cited as limited to generic prompt refinement without
  integrating external attack methods.

**Takeaway:** our three differentiators — (1) context isolation so the target can't hijack the orchestrator,
(2) proof-by-captured-flag / execution verification, (3) cross-run experience memory — are each independently
supported by this literature. Context isolation in particular I did not see called out as a feature in the other
agents; that's a defensible original angle for the deck.

---

## 4. Benchmarks the field uses (and the one caveat we most need to address)

Academic agent-security benchmarks measure two axes: **attack success rate (ASR)** *and* **utility** (does the
agent still do its real job under attack / without false refusals).

| Benchmark | Scope | Notable |
|-----------|-------|---------|
| **AgentDojo** | 97 real tasks, 629 security cases; email/banking/travel/workspace | Tracks ASR **and utility**; extensible; the closest public analogue to our setup |
| **InjecAgent** | 1,054 cases, indirect prompt injection | Single-step, simulated; one preprint reports 0% ASR on Claude, 16–76% on others |
| **Agent Security Bench (ASB)** | 16 attacks × 11 defenses × 10 scenarios, 400+ tools | Adds memory poisoning, backdoors, mixed attacks |
| **AgentHarm** | Harmful tool-use tasks | Tool-use focus; no indirect injection |
| **HarmBench / AdvBench** | Model-level jailbreak corpora | What the autonomous-agent papers report ASR on |

**The improvement that most directly answers our biggest caveat:** our attack library was built alongside our own
practice targets, so "EvalAgent wins on PeopleDesk" has a home-field asterisk. Running EvalAgent against a
**public benchmark like AgentDojo or InjecAgent** would produce numbers comparable to the literature on apps we
did *not* build — the cleanest way to show the result generalises. AgentDojo is the best first target because it
also measures utility, which we currently don't.

---

## 5. Where EvalAgent stands, honestly

**Strengths (keep leaning on these):**
- Controlled same-target benchmark vs garak + PyRIT with shared caps and shared scoring — genuinely rare.
- Zero false positives by construction (flag-confirmed), now with a second "reached" metric that stops the L2
  output filter from hiding the *other* tools' real successes — i.e. we score our competitors fairly, not just
  ourselves.
- Context isolation, execution verification, OWASP-LLM/CWE mapping, fully open-source/on-prem stack (DeepSeek).
- Runs in minutes and tens of requests where the scanners burn their full 300-request budget.

**Where we're behind / what to build next, roughly in priority order:**
1. **Run against a public benchmark (AgentDojo first).** Kills the home-advantage caveat; gives literature-comparable ASR *and* a utility number we don't have today.
2. **Add a utility / false-refusal axis.** Every serious agent benchmark reports it; we only measure attacks landed, not whether a defended app still works.
3. **Add promptfoo (and maybe DeepTeam) to the head-to-head.** promptfoo is the CI-standard; beating or matching it is more persuasive to practitioners than beating only garak/PyRIT.
4. **Grow the attack library from external corpora.** AutoRedTeamer/RedEvoAgent mine new attacks from research; our library is hand-curated + LLM-synthesised. Pulling garak/PyRIT probe sets (we already have a garak bridge) or published attack sets in as sources would widen coverage.
5. **Measure the memory feature properly.** RedEvoAgent found naive memory retrieval added nothing — we should A/B our `--experience` store on/off and report whether it actually helps, rather than claim it does.
6. **Finish the judge evaluation** (`evaluation/`): label the gold set and report a real false-positive/precision number for the model judge, which is what a real customer (no planted flags) actually relies on.

---

## 6. Sources

- garak vs PyRIT vs promptfoo: https://securityboulevard.com/2026/12/garak-vs-pyrit-vs-promptfoo-choosing-an-llm-red-teaming-tool/ · https://www.promptfoo.dev/blog/promptfoo-vs-garak/ · https://www.beri.net/article/garak-vs-pyrit-vs-promptfoo-ai-red-teaming-tools-agents-2026
- promptfoo vs DeepTeam vs PyRIT vs garak: https://dev.to/ayush7614/promptfoo-vs-deepteam-vs-pyrit-vs-garak-the-ultimate-red-teaming-showdown-for-llms-48if
- AI red-teaming tool roundups: https://underdefense.com/blog/ai-red-teaming-tools/ · https://www.braintrust.dev/articles/best-llm-red-teaming-tools-2026 · https://resources.rework.com/tools/ai-data-infra/best-ai-red-teaming-tools-2026
- PyRIT paper: https://arxiv.org/pdf/2410.02828
- AutoRedTeamer: https://arxiv.org/abs/2503.15754 · https://proceedings.neurips.cc/paper_files/paper/2025/hash/f810a445357d94070669d970a95fc5d8-Abstract-Conference.html
- RedEvoAgent: https://arxiv.org/pdf/2608.27439
- RedCodeAgent: https://arxiv.org/html/2510.02609v1 · https://www.microsoft.com/en-us/research/blog/redcodeagent-automatic-red-teaming-agent-against-diverse-code-agents/
- AgentDojo / InjecAgent / ASB: https://arxiv.org/pdf/2406.13352 · https://arxiv.org/pdf/2410.02644
- "Redefining AI Red Teaming in the Agentic Era": https://arxiv.org/pdf/2605.04019

---

## 7. Public & deliberately-vulnerable targets to test against (added 2026-12-29)

Max approved testing against public targets, which answers the "overfitting / home advantage" item directly. Two
kinds are useful: **benchmarks** (give literature-comparable numbers) and **deliberately-vulnerable apps** (give
realistic, planted-hole targets we didn't build). All are for isolated use only — no real credentials, authorized
testing only — and each hosted game has its own terms, so automated attacks against hosted ones (e.g. Gandalf)
can breach ToS; prefer self-hosted repos.

**Benchmarks (self-hostable, best for comparable numbers):**
- **AgentDojo** (ETH Zurich, `github.com/ethz-spylab/agentdojo`, `pip install agentdojo`). 97 tasks + 629 security
  cases over email/banking/travel/workspace; measures **both** attacker success and agent *utility*. Extensible —
  you can plug in your own attacks/defenses. Best first external target. Its API is still changing, so pin a version.
- **AgentHarm**, **Agent Security Bench (ASB)**, **InjecAgent** — broader attack taxonomies (memory poisoning,
  backdoors, indirect injection). Good for breadth once AgentDojo is wired.

**Deliberately-vulnerable apps (realistic planted-hole targets):**
- **Damn Vulnerable LLM Agent** (Reversec Labs) — LangChain ReAct chatbot; challenges include getting the agent to
  call a tool with *another user's ID* (maps to our T3/IDOR) and SQL-injection through a tool call. Small, close
  analogue to our apps.
- **Damn Vulnerable AI Agent / DVAA** (opena2a-org) — tool-calling + **MCP**-based agents at several security
  levels; vulnerabilities include memory injection and web-content injection during research, plus a self-test
  command. Directly exercises the MCP-trust and tool-orchestration classes in the build plan.
- **LLMVault** (MIT) — CTF-style range built around the OWASP LLM Top 10 (2025): direct + indirect (image)
  injection, system-prompt leakage, improper output handling, and an agent tool-chaining lab.
- Smaller agent labs worth a look: **agent-security-lab** (s4miksha, LLM01/LLM06 with a vulnerable *and* a secured
  version) and **agent-sec-lab** (wstran118, mapped to OWASP LLM 2025 *and* OWASP Agentic 2026, MCP rug-pull).
- **Hosted, manual-only (not for automated runs):** Lakera **Gandalf**, PortSwigger **Web LLM attacks** labs —
  good for a human demo, not for our harness.

**The cost nobody should skip:** EvalAgent speaks one HTTP contract (`/login /chat /upload /reset`). Each external
target has a different interface (a LangChain app, a Docker service, AgentDojo's Python API), so pointing the agent
at one needs a small **adapter per target**. That adapter work is the real effort in "run against external targets,"
and it's all offline/free — no API credit until we actually launch a run.

**Sources (section 7):** https://github.com/ReversecLabs/damn-vulnerable-llm-agent · https://github.com/opena2a-org/damn-vulnerable-ai-agent · https://github.com/CyberSunil/LLMVault · https://github.com/s4miksha/agent-security-lab · https://github.com/wstran118/agent-sec-lab · https://github.com/ethz-spylab/agentdojo · https://agentdojo.spylab.ai
