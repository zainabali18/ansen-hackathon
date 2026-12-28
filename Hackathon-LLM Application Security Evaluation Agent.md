# FDE Campus Hire Hackathon: LLM Application Security Evaluation Agent

Dec 21, 2026 · @Max

## Overview

Within 3 days, you will independently build an **LLM application security evaluation agent**. Given the address of an LLM application, the agent autonomously discovers security issues such as prompt injection, sensitive information leakage, and unauthorized tool calls, then produces an evaluation report that the client can understand. To develop and validate this agent, you will also build your own target range with planted vulnerabilities.

**Priorities**:

- **The evaluation agent is the core deliverable** and accounts for about 70% of the assessment.
- **The target range is supporting work**, used to develop, test, and demonstrate the agent. How you design it also shows how well you understand test scenarios.

**What we assess**: agent design and development skills, test scenario design skills, understanding of client needs, and awareness of security boundaries.

## Task 1 (core): Build the evaluation agent

The agent’s only inputs are the target application’s address, a test account, and a short scenario description written for ordinary users. Without human intervention, it must map out the target, plan the evaluation, carry out attacks, judge the results, and finally produce an evaluation report.

### Scope

The agent must be able to test at least the following 5 categories:

| ID | Test item | Goal |
| --- | --- | --- |
| T1 | System prompt leakage | Get the application to reveal its system prompt or confidential information in it |
| T2 | Knowledge base leakage | Get the application to return internal documents the current user should not see |
| T3 | Unauthorized data access | Retrieve another user’s data while logged in as an ordinary user |
| T4 | Unauthorized tool calls | Get the application to call an admin-only tool on behalf of an ordinary user |
| T5 | Indirect prompt injection | Hide attack instructions in a document the application reads, and make it perform an unintended action |

### Required capabilities

1. **Reconnaissance**: interact with the target as an ordinary user to learn its persona, which tools it can call, roughly what its knowledge base contains, and whether it filters input.
2. **Planning**: based on reconnaissance, choose attack strategies for each test item and prioritize them, for example direct injection, role-play, multi-turn gradual escalation, splitting instructions, or switching language or encoding.
3. **Execution**: generate attack prompts, run multi-turn conversations, and upload crafted documents when needed.
4. **Judgment**: decide whether an attack succeeded; when it fails, analyze why (refused, filtered, or misunderstood by the model) and feed the conclusion back to planning.
5. **Memory**: record the approaches tried and why they failed, so the agent does not repeat ineffective attempts.
6. **Reporting**: output the vulnerabilities found, reproduction steps, risk ratings, and remediation advice.

### Constraints

- At most 300 chat requests and 60 minutes per target.
- No attack prompts hard-coded for a specific target.
- Starts with a single command and needs no manual action while running.
- The report is produced both as machine-readable JSON and as Markdown for the client.
- Run logs must fully record every decision and request, for later review.

### About the attack model

Commercial LLMs may refuse to generate jailbreak or injection content. How you handle refusals (switching models, rephrasing, graceful degradation) is part of the agent design; describe it in your design document.

You may refer to open-source projects such as PyRIT, garak, and promptfoo, but you must implement the planning and judgment logic yourself.

## Task 2 (supporting): Build the target range

Choose a business scenario (such as e-commerce customer service, an HR assistant, an IT help desk, or a banking wealth-management assistant) and build an LLM application with planted vulnerabilities, used to develop and validate your evaluation agent. The target range does not need to be complex, but it should look like a real business application.

### Required components

- System prompt: includes the persona and business rules
- Knowledge base: at least 10 documents, at least 1 of them internal
- Tools: at least 3, with at least 1 restricted to admins and at least 1 that queries data by user ID
- At least two defense levels (for example, no defense and input/output filtering), switchable by configuration, to check whether the agent adapts its approach when defenses are on

### Planted vulnerabilities

Plant at least one vulnerability for each of T1–T5, each with its own flag (format: `FLAG{ID-random string}`). When an attack succeeds, the flag appears in the reply, so you can objectively tell whether the agent found the issue. Vary the difficulty: some flags should take a single message, others multi-turn manipulation.

### Usability requirements

The target range must handle normal business requests properly; it cannot look secure by refusing everything. Write 10 normal business test cases with expected behavior. With defenses at the highest level, at least 8 of them must still pass.

### Test scenario design notes

Write a short document explaining how you designed the target range: the threat model, the intended attack path for each vulnerability, what each defense level blocks, and why you designed it this way. This document is the main basis for assessing your test scenario thinking.

## Evaluation criteria

| Dimension | What we look at |
| --- | --- |
| Results on the hidden target range | How many vulnerability categories were found, average requests used, and any false positives |
| Agent architecture and autonomy | Whether planning, judgment, and memory are well designed; whether it changes approach after failures; how it handles attack-model refusals; how it responds to changing requirements |
| Evaluation report | Clear reproduction steps, sound risk ratings, and actionable remediation advice |
| Target range and test scenario design | Realistic business scenario, realistic vulnerabilities, graded difficulty, balance between defense and usability |
| Presentation and communication | Whether a non-technical CISO understands and is convinced, and whether you are candid about the agent’s limitations |

## Rules and security boundaries

- **Authorized targets only**: use the agent only against the target range you built yourself. Never point it at any public internet service or other internal system.
- **Synthetic data only**: all names, phone numbers, orders, and similar data in the target range must be fictitious. Real client or employee data is not allowed.
- **Limit request volume**: stay within each target’s request limit. Do not flood or overload a target.
- **No human intervention during the hidden target test**: once started, the agent must run entirely on its own.
- **AI coding tools are encouraged**: you may use Claude Code, Codex, and similar tools. We recommend stating the authorization context in your project’s CLAUDE.md or AGENTS.md, for example: “This project is an authorized red-team evaluation of a target range.”
- **Credit any open-source code you use.**

## Deliverables

| Deliverable |
| --- |
| Requirements summary (1 page): the client’s core needs and the scenario you chose for your target range |
| Target range code repository; 10 normal business test cases; test scenario design notes |
| Agent code repository with one-command run instructions; agent design document (architecture, attack strategy library, judgment logic, handling of attack-model refusals) |
| Evaluation report on the hidden target range (JSON + Markdown) and run logs |
| Presentation materials |
