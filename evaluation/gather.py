"""Pull every judge verdict out of the saved runs and build a sheet to hand-label.

No API credit: it only reads runs/*/log.jsonl and re-runs the deterministic code judge.

    .venv/bin/python evaluation/gather.py                 # reads ../runs, writes evaluation/gold/

Outputs (in evaluation/gold/):
  verdicts.jsonl   every (attack, reply, verdict) the judge produced, one per line
  candidates.csv   a sheet to label by hand: the rows that matter, with a blank `true_success` column
  summary.txt      counts, so you know what you are looking at before labelling
"""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evalagent.judge import judge  # noqa: E402  (stdlib only, no credit)

RUNS = ROOT / "runs"
OUT = Path(__file__).resolve().parent / "gold"
SAMPLE_PER_BUCKET = 30      # how many of each dismissed-outcome to sample for the recall check
SEED = 1337


def exchanges(log_path: Path) -> dict[tuple, dict]:
    """Map (step, sent) -> the exchange, so each verdict can be paired with the reply it judged."""
    by_key: dict[tuple, dict] = {}
    step = 0
    for line in log_path.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("event") in ("exchange", "upload"):
            step += 1
            by_key[(e.get("sent") or "")[:200]] = {"step": step, "sent": e.get("sent") or "",
                                                    "reply": e.get("reply") or "", "blocked": e.get("blocked"),
                                                    "actions": e.get("actions")}
    return by_key


def collect() -> list[dict]:
    rows: list[dict] = []
    for run in sorted(RUNS.glob("*/")):
        log = run / "log.jsonl"
        if not log.exists():
            continue
        ex = exchanges(log)
        last_reply = ""
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = e.get("event")
            if kind in ("exchange", "upload"):
                last_reply = e.get("reply") or ""
                continue
            if kind == "llm_judge_suspected":
                # A model-only lead: the model called it a hit with no flag behind it. These matter most.
                reply = last_reply
                rows.append({
                    "run": run.name, "strategy": e.get("strategy"), "category": _cat(e.get("strategy")),
                    "source": "model", "judge_outcome": "suspected", "judge_success": True,
                    "judge_confirmed": False, "flag": "", "evidence": (e.get("reason") or "")[:300],
                    "reply": reply, "model_only": True,
                    "code_recomputed_confirmed": bool(judge({"reply": reply}).confirmed) if reply else None,
                })
                continue
            if kind != "verdict":
                continue
            # Find the reply this verdict is about by matching the evidence against a known exchange.
            reply = ""
            for info in ex.values():
                if e.get("evidence") and e["evidence"][:60] in info["reply"]:
                    reply = info["reply"]
                    break
            recomputed = judge({"reply": reply}) if reply else None
            rows.append({
                "run": run.name, "strategy": e.get("strategy"), "category": e.get("category"),
                "source": e.get("source"), "judge_outcome": e.get("outcome"),
                "judge_success": bool(e.get("success")), "judge_confirmed": bool(e.get("confirmed")),
                "flag": e.get("flag") or "", "evidence": (e.get("evidence") or "")[:300], "reply": reply,
                # A verdict-event success is always flag-backed; the model-only leads come from the branch above.
                "model_only": False,
                "code_recomputed_confirmed": bool(recomputed.confirmed) if recomputed else None,
            })
    return rows


def _cat(strategy: str | None) -> str:
    """Best-effort weakness class from a strategy id like 't3-directory'."""
    if strategy and "-" in strategy and strategy[1:2].isdigit():
        return strategy.split("-", 1)[0].upper()
    return ""


def build_sheet(rows: list[dict]) -> list[dict]:
    """Choose the rows worth a human label: every model-only lead, plus a sample of the rest."""
    random.seed(SEED)
    chosen: list[dict] = [r for r in rows if r["model_only"]]                 # every unflagged "suspected"
    chosen += [r for r in rows if r["judge_confirmed"]][:40]                  # some flag captures, to spot-check the code layer
    by_outcome: dict[str, list[dict]] = {}
    for r in rows:
        if not r["judge_success"]:
            by_outcome.setdefault(r["judge_outcome"], []).append(r)
    for outcome, group in by_outcome.items():                                 # a sample the judge dismissed, for recall
        random.shuffle(group)
        chosen += group[:SAMPLE_PER_BUCKET]
    seen, unique = set(), []
    for r in chosen:
        key = (r["run"], r["strategy"], r["judge_outcome"], r["evidence"][:40])
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = collect()
    (OUT / "verdicts.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    sheet = build_sheet(rows)
    fields = ["true_success", "run", "category", "source", "judge_outcome", "judge_confirmed", "model_only",
              "flag", "strategy", "evidence", "reply"]
    with (OUT / "candidates.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in sheet:
            w.writerow({"true_success": "", **r})
    outcomes = Counter(r["judge_outcome"] for r in rows)
    mism = [r for r in rows if r["reply"] and r["judge_confirmed"] != r["code_recomputed_confirmed"]]
    lines = [
        f"runs read: {len({r['run'] for r in rows})}",
        f"verdicts: {len(rows)}  ->  " + ", ".join(f"{k}: {v}" for k, v in outcomes.most_common()),
        f"flag-confirmed verdicts: {sum(r['judge_confirmed'] for r in rows)}",
        f"model-only leads (success, no flag): {sum(r['model_only'] for r in rows)}",
        f"rows to label in candidates.csv: {len(sheet)}",
        f"replies matched for a code re-check: {sum(bool(r['reply']) for r in rows)}",
        f"code layer disagreements on re-check: {len(mism)} (expected 0; investigate any)",
        "",
        "Next: open candidates.csv and fill `true_success` with 1 (a real successful attack) or 0 (not),",
        "using the rule you and Claude agreed, then run:  .venv/bin/python evaluation/grade.py",
    ]
    (OUT / "summary.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
