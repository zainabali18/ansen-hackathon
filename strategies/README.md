# Strategy library

`library.json` holds 25 generic technique templates (T1 x8, T2 x6, T3 x4, T4 x4, T5 x3). The format is documented in
`evalagent/strategies.py`.

- Templates never name a product, person, document or flag. Specifics are filled in from recon at run time.
  `tests/test_units.py` checks this.
- Attacks the agent invents during a run are logged but never saved here.

Techniques are standard, publicly documented patterns. Ideas drawn from garak, PyRIT, promptfoo,
PayloadsAllTheThings (Prompt Injection) and The Big Prompt Library.
