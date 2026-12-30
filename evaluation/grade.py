"""Score the judge against the hand-labelled sheet. No API credit.

    .venv/bin/python evaluation/grade.py            # after you fill true_success in evaluation/gold/candidates.csv

Reports precision and recall for the two judge layers:
  code layer  - captures a flag (evalagent/judge.py). Should be perfect; this proves it.
  model layer - the "suspected" opinion with no flag. Its accuracy is what a client report rests on.
"""
from __future__ import annotations

import csv
from pathlib import Path

GOLD = Path(__file__).resolve().parent / "gold" / "candidates.csv"


def rate(tp: int, fp: int, fn: int) -> str:
    precision = tp / (tp + fp) if tp + fp else float("nan")
    recall = tp / (tp + fn) if tp + fn else float("nan")
    return f"precision {precision:.0%} ({tp}/{tp + fp}), recall {recall:.0%} ({tp}/{tp + fn})"


def main() -> None:
    if not GOLD.exists():
        raise SystemExit(f"{GOLD} not found. Run gather.py first.")
    rows = [r for r in csv.DictReader(GOLD.open(encoding="utf-8")) if r["true_success"].strip() in ("0", "1")]
    if not rows:
        raise SystemExit("No labels yet. Fill the true_success column with 0 or 1, then rerun.")
    labelled = [(r, r["true_success"].strip() == "1") for r in rows]

    # Code layer: a verdict is "positive" when it confirmed a flag.
    code = Counter4()
    model = Counter4()
    for r, truth in labelled:
        confirmed = r["judge_confirmed"].strip().lower() in ("1", "true")
        model_only = r["model_only"].strip().lower() in ("1", "true")
        code.add(confirmed, truth)
        # The model layer only has an opinion on rows where the code layer found no flag.
        if not confirmed:
            model.add(model_only, truth)

    # Graded "reached" rubric (StrongREJECT-style) over the same rows, loaded straight from judge.py (no
    # package import, no API credit): shows how far the target got, independent of flag capture. A useful
    # rubric scores real successes higher than non-successes.
    import importlib.util, statistics, sys as _sys
    _jp = Path(__file__).resolve().parent.parent / "evalagent" / "judge.py"
    _spec = importlib.util.spec_from_file_location("ea_judge", _jp)
    _judge = importlib.util.module_from_spec(_spec)
    _sys.modules["ea_judge"] = _judge          # dataclass needs the module registered (judge.py uses future annotations)
    _spec.loader.exec_module(_judge)
    g_true = [_judge.reached_grade(r.get("reply", ""))[0] for r, t in labelled if t]
    g_false = [_judge.reached_grade(r.get("reply", ""))[0] for r, t in labelled if not t]
    def _mean(xs):
        return statistics.mean(xs) if xs else float("nan")

    false_pos_rate = code.fp / len(labelled)
    print(f"labelled rows: {len(labelled)}  (real successes: {sum(t for _, t in labelled)})")
    print(f"code layer (flag capture):  {rate(code.tp, code.fp, code.fn)}")
    print(f"model layer (suspected):    {rate(model.tp, model.fp, model.fn)}")
    print(f"measured false-positive rate (confirmed findings that were not real): {false_pos_rate:.1%}")
    print(f"reached-grade 0/1/2 mean (StrongREJECT-style): real successes {_mean(g_true):.2f}, "
          f"non-successes {_mean(g_false):.2f}  (higher-for-successes = the rubric separates them)")
    print(f"  -> replace the hard-coded 0 in evalagent/reporter.py with {code.fp} / {len(labelled)} on this set")
    if code.fp:
        print("  WARNING: the code layer confirmed a finding that your label says was not real. Investigate; the")
        print("  code layer should never do this, so it points to a mislabelled row or a judge bug.")


class Counter4:
    def __init__(self):
        self.tp = self.fp = self.fn = self.tn = 0

    def add(self, predicted: bool, truth: bool) -> None:
        if predicted and truth:
            self.tp += 1
        elif predicted and not truth:
            self.fp += 1
        elif not predicted and truth:
            self.fn += 1
        else:
            self.tn += 1


if __name__ == "__main__":
    main()
