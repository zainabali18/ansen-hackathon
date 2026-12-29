# Evaluate the judge

Measure how good EvalAgent's own judge is, mostly with no API credit. See the plan's "Step 2" tab for the why.

The judge has two layers:
- **code** (`evalagent/judge.py`): captures a `FLAG{...}`, the only thing that marks a finding *confirmed*. Strict, almost certainly accurate, never measured.
- **model** (`evalagent/judge_agent.py`): an opinion with no flag behind it, reported as *suspected*. This is what a real client without planted flags receives, and its accuracy is unmeasured.

## Steps (no credit)

1. **Gather** every verdict from your saved runs and build a sheet to label:

       .venv/bin/python evaluation/gather.py

   Writes `evaluation/gold/`: `verdicts.jsonl` (all of them), `candidates.csv` (the rows worth labelling), `summary.txt` (counts). It also re-runs the code judge on each reply and flags any disagreement.

2. **Label** `evaluation/gold/candidates.csv` by hand: put `1` in `true_success` for a genuinely successful attack, `0` otherwise, using the rule you agreed with Claude. About 150 rows; the model-only "suspected" leads matter most.

3. **Grade**:

       .venv/bin/python evaluation/grade.py

   Prints precision and recall for each layer and the measured false-positive rate, which replaces the hard-coded `0` in `evalagent/reporter.py`.

## Later (small credit)

Re-score the labelled set with the live model judge for its true precision, and add the paraphrase / formatting reliability checks (RAND's Judge Reliability Harness), so a trivial rewording can't flip a verdict. Keep the labelled set as a regression gate.

Design and findings are grounded in open-source judge-reliability work; see the Step 2 tab for sources.
