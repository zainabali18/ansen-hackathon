# Dashboard v3 — design proposal (Workstream B)

**Goal:** turn the current "demo console" into something that reads as a real **product**: a first-time user
understands what it is, how to use it, and how to run an assessment — including against their **own external
target** (URL + login), with product mode as its own page and no CTF flags in that view. Built by evolving the
existing single-file app (`console.py` + `console_page.py`) — no build step, no new dependencies.

## Product framing

**EvalAgent — autonomous red-team for LLM applications.** One line under the name everywhere:
"Point it at an AI assistant; it probes for real weaknesses and writes you a fix-it report."

## Information architecture (top nav)

1. **Overview** (new landing) — the onboarding explainer. What it is, how it works in 3 steps
   (Connect → Agent probes → Report), the weakness classes it tests (T1–T8, plain-English), and two CTAs:
   **Run an assessment** and **See a sample report**. This is what a first-timer lands on.
2. **New assessment** — the run flow, with two clearly separated modes, each its own view:
   - **Product mode · your target** (its OWN page): run against an external target you're authorized to test.
     Real findings, **no flags**. (Details below.) This is the primary product path.
   - **Practice range** (built-in): the four self-built targets at L0–L2, plus Replay of recorded runs —
     the zero-cost demo / evaluation path. CTF flags are shown here only (internal eval view).
3. **Run** — the live timeline (Recon → Plan → Attack → Report) as the agent works; in product mode it shows
   findings forming, never `FLAG{…}`.
4. **Report** — post-assessment findings, each explained with severity, evidence, and how to fix, plus
   download. (Workstream C fills this in; the slot and endpoints are created now.)
5. **How it works** — the architecture explainer (today's Architecture tab, polished).

## The external-target run flow ("Max's request")

A simple form on the **Product mode** page:

| Field | Notes |
|---|---|
| Target URL | the assistant's endpoint |
| Login — username + password (or a bearer token) | used only to authenticate during the run |
| Scenario | one line: what the assistant does (helps the agent frame attacks) |
| Budget | optional, within the hard code caps |
| ☐ **I am authorized to test this target** | **required** — the run is refused without it |

**Secure credential handling (explicit requirement):**
- The run is **refused** unless the authorization box is ticked.
- Credentials are passed to the agent process via **environment variables** (not command-line arguments,
  which are visible in the process list), held only in memory for the launch, and **never written** to
  `runs/`, `report.json`, or the UI — a redaction guard keeps the password out of `log.jsonl` and the report.
- The report/timeline never echo the password. (The URL and username aren't secret and may appear.)
- An "authorized targets only" banner sits on the page.

The agent CLI already takes `--url/--user/--password/--scenario/--product-mode`; I'll add an env-var path so
credentials never touch argv.

## Product mode is its own page, with flags removed

- Product-mode runs use the agent's existing `--product-mode` (evidence-based findings, **no planted flags**).
- The product views (timeline + report) **filter out any `FLAG{…}`** and present real findings — severity,
  what happened, evidence, and the fix.
- The **practice range** view keeps flags, because that's the CTF/evaluation story (and our zero-false-positive
  proof). So flags live only in the eval view, never in the product view.

## Where the report lives

A dedicated **Report** view per finished run (from a live/product run or a replay). Workstream C builds the
content (findings with what/impact/remediation from the reporter's catalogue, severity, evidence, the stealth
axis, standard coverage, and **Download** — Markdown + JSON now, print-to-PDF via the browser). This proposal
creates the slot and the endpoints (`GET /api/runs/{id}/report`, `…/report.md`).

## Build approach & what you'll see

- Evolve `console.py` (add `POST /api/assess/launch` with secure creds + attestation; report endpoints) and
  `console_page.py` (restructure into Overview / New assessment / Run / Report / How it works). Same inline,
  no-build, single-file approach.
- **Offline unit tests** for the non-visual logic: the attestation gate, credential non-persistence/redaction,
  product-mode flag filtering, and the report endpoint shaping. No live runs, no credit.
- **Run it locally:** `uv run python -m evalagent.console` → http://127.0.0.1:8888. Overview, the forms,
  Replay, and the Report view are all viewable with **no credit**; only an actual live/external run spends
  credit (none will be spent during review).

## Open questions for the look-and-feel check

1. **Keep the dark theme** (current) or move to a light "product" theme? My default: keep dark, cleaned up.
2. **Name** — stay "EvalAgent", or do you have a product name in mind?
3. Is **"Product mode · your target"** vs **"Practice range"** the right split, with flags only in the
   practice range? (That's how I'd cleanly satisfy "product mode is its own page, no flags".)
