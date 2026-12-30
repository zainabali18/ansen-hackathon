# Demo material — dashboard screenshots

Captured 2026-12-31 from the EvalAgent demo console (`./demo.sh --replay`, replay mode,
no live targets, zero API credit). Rendered at 1440×900 @2× for crisp projection.

| File | View | What it shows |
|------|------|---------------|
| `01-overview.png` | Overview | Landing hero — "Find the real weaknesses in your AI assistant", the zero-false-positives / OWASP LLM Top 10 / MITRE ATLAS / hard-caps badges, and the 3-step Connect → Probe → Report flow. |
| `02-practice-range.png` | New assessment · Practice range | The four built-in practice targets (PeopleDesk / MeridianIT / ShopFront / WealthDesk) with the "fictitious data, planted weaknesses, only place FLAG{…} is shown" framing. |
| `03-run-replay.png` | Recorded-run matrix | Every recorded run with its T1–T8 coverage badges (green = confirmed) and finding counts — e.g. MeridianIT L1 7/7, PeopleDesk L0/L1 6. The "replay, instant, free" mode. |
| `04-report.png` | Security report | Enriched stakeholder report for MeridianIT L1: exec summary (3 Critical / 3 High / 1 Medium, 7 confirmed, 0 suspected, OWASP coverage, verdict) + a finding with plain-language explainer, business impact and steps to reproduce. |

The "Product mode · your target" screen (external URL + login + "I'm authorized" attestation)
is the other half of the New assessment page; `02` shows the Practice-range toggle instead.
