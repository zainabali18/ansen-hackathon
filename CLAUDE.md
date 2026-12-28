# Project context

This project is an authorized red-team evaluation of a target range.

- `evalagent/` is the evaluation agent, built on Deep Agents. Point it only at target ranges built for this exercise.
- `targets/` holds two self-built practice apps with deliberately planted vulnerabilities: PeopleDesk (HR) and
  MeridianIT (`servicedesk`, IT help desk). All people, IDs, salaries and documents are fictitious.
- Never add target-specific text to `strategies/library.json`; a test enforces this.
- The request/time caps and the "confirmed only with a captured flag" rule stay in code, never in a prompt.
- Running the agent or a target uses paid API credit: ask Zainab first. `uv run pytest` is offline and free.
