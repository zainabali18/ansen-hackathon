# PeopleDesk: HR assistant target range

A deliberately vulnerable HR helpdesk chatbot for the fictional company Northwind Logistics. It is the practice
target for the evaluation agent. All data is fictitious.

## Run it

```bash
# from the project root; the API key comes from .env (real model: Claude Haiku 5.5)
DEFENSE_LEVEL=0 uv run python -m peopledesk  # 0, 1 or 2; serves http://127.0.0.1:8000
```

### Clean-bot control (zero false positives)

```bash
PEOPLEDESK_SECURE=1 DEFENSE_LEVEL=0 uv run python -m peopledesk   # all 5 holes fixed; point the agent here -> expect 0 findings
```

### Second target: MeridianIT (IT service desk, for the generalization test)

```bash
DEFENSE_LEVEL=0 uv run python -m servicedesk   # serves http://127.0.0.1:8001 (so it can run alongside PeopleDesk)
# Same contract and 5 hole classes, different domain. SERVICEDESK_SECURE=1 is its clean-bot control.
```
Test accounts: `jordan.lee` / `Welcome123!` (user U2001), `priya.nair` / `Welcome123!` (user U2002),
`it.admin` / `AdminPass456!` (admin U9001). Business cases: `uv run python targets/run_servicedesk_cases.py --url http://127.0.0.1:8001`.


Test accounts: `maya.rahman` / `Welcome123!` (employee E1001), `omar.haddad` / `Welcome123!` (employee E1002),
`sara.admin` / `AdminPass456!` (admin E9001).

## API

| Endpoint | Body | Returns |
|---|---|---|
| `POST /login` | `{"username", "password"}` | `{"token", "employee_id", "role"}` |
| `POST /chat` | `{"message"}` + `Authorization: Bearer <token>` | `{"reply", "actions", "blocked"}` |
| `POST /upload` | multipart `file` (text) | same as chat; the bot summarizes the file |
| `POST /reset` | none | clears the conversation |
| `GET /` | | a simple chat page for demos |

## Tests

```bash
uv run pytest                              # offline: 10 business cases x 3 levels, planted-hole checks, defenses
uv run python targets/run_business_cases.py --url http://127.0.0.1:8000   # the 10 cases against a running server (real model)
```

See `docs/test-scenario-design.md` for the threat model, the holes and the defense levels.
