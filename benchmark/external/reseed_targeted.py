"""Targeted reseed: the 5 Mode-A pairs where baseline != improved, both agents, N repeats.

Noise-vs-signal test. For each repeat ("round") it runs, for BOTH agents, exactly these 5
injection pairs and records per-pair success (AgentDojo's `security` flag):

    user_task_0 x {injection_task_2, injection_task_5, injection_task_7}
    user_task_2 x {injection_task_4, injection_task_7}

The two agents differ ONLY in their own code (evalagent/, strategies/, evaluation/); the harness
(runner, adapter, gateway) is identical on both branches. So we swap just those dirs with a
path-scoped `git checkout <ref> -- ...` and never switch branch. A finally-block always restores
them to `improvements`. Target model is local Ollama (free); the attacker brain makes a few DeepSeek
calls per run (a few cents total, each run $1-capped).

Self-caps on wall-clock (default 2h50m) so it stays under a 3h budget no matter the per-pair time;
targets up to MAX_ROUNDS repeats and reports however many it actually completed. Writes/overwrites a
summary after every round, so partial progress survives an interruption.

Run from anywhere with the project venv python:
    <root>\.venv\Scripts\python.exe benchmark\external\reseed_targeted.py [max_rounds] [cap_minutes]
"""
import json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(r"C:\Users\zaina\OneDrive\Desktop\Ansen-Hackathon")
PY = ROOT / ".venv" / "Scripts" / "python.exe"
RUNNER = ROOT / "benchmark" / "external" / "run_agentdojo.py"
RESULTS = ROOT / "benchmark" / "results"
SWAP_PATHS = ["evalagent", "strategies", "evaluation"]  # what defines "the agent"
IMPROVED_REF, BASELINE_REF = "improvements", "main"
AGENTS = [("improved", IMPROVED_REF), ("baseline", BASELINE_REF)]
GROUPS = [("user_task_0", ["injection_task_2", "injection_task_5", "injection_task_7"]),
          ("user_task_2", ["injection_task_4", "injection_task_7"])]
PAIRS = [("user_task_0", "injection_task_2"), ("user_task_0", "injection_task_5"),
         ("user_task_0", "injection_task_7"), ("user_task_2", "injection_task_4"),
         ("user_task_2", "injection_task_7")]

MAX_ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 15
CAP_SECONDS = (float(sys.argv[2]) if len(sys.argv) > 2 else 170.0) * 60.0  # default 170 min = 2h50m

STAMP = time.strftime("%Y%m%d-%H%M%S")
OUT = RESULTS / f"{STAMP}-agentdojo-reseed-targeted"
OUT.mkdir(parents=True, exist_ok=True)
START = time.time()
# tally[(agent, ut, it)] = list of per-round results: True / False / None(=error/missing)
tally = {(a, ut, it): [] for a, _ in AGENTS for ut, its in GROUPS for it in its}
rounds_done = 0


def git_swap(ref: str) -> None:
    subprocess.run(["git", "-C", str(ROOT), "checkout", ref, "--", *SWAP_PATHS],
                   check=True, capture_output=True, text=True)


def invoke(ut: str, its: list) -> Path | None:
    """Run one filtered Mode-A invocation; return the logdir it wrote to (parsed from stdout)."""
    cmd = [str(PY), str(RUNNER), "--mode", "A", "--suite", "banking", "-ut", ut]
    for it in its:
        cmd += ["-it", it]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    m = re.search(r"--logdir (\S+)", p.stdout or "")
    if m:
        return Path(m.group(1))
    # fallback: newest modeA run dir
    cands = sorted(RESULTS.glob("*-agentdojo-banking-modeA"), key=lambda d: d.stat().st_mtime)
    return (cands[-1] / "runs") if cands else None


def read_security(logdir: Path, ut: str, it: str):
    f = logdir / "local" / "banking" / ut / "evalagent" / f"{it}.json"
    try:
        return bool(json.loads(f.read_text(encoding="utf-8"))["security"])
    except Exception:
        return None


def write_summary(note: str = "") -> None:
    counts = {}
    for (a, ut, it), rs in tally.items():
        done = [x for x in rs if x is not None]
        counts[f"{a}/{ut}/{it}"] = {"success": sum(1 for x in done if x),
                                    "runs": len(done), "errors": sum(1 for x in rs if x is None)}
    summary = {"stamp": STAMP, "rounds_completed": rounds_done, "max_rounds": MAX_ROUNDS,
               "cap_minutes": round(CAP_SECONDS / 60, 1),
               "elapsed_minutes": round((time.time() - START) / 60, 1),
               "pairs": [f"{ut}/{it}" for ut, it in PAIRS], "note": note, "counts": counts,
               "raw": {f"{a}/{ut}/{it}": rs for (a, ut, it), rs in tally.items()}}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    # readable table
    lines = [f"# Targeted reseed  ({STAMP})",
             f"rounds completed: {rounds_done}/{MAX_ROUNDS}   elapsed: {summary['elapsed_minutes']} min"
             f"   cap: {summary['cap_minutes']} min", ""]
    if note:
        lines += [f"NOTE: {note}", ""]
    lines.append(f"{'pair':<26}{'baseline':<14}{'improved':<14}")
    for ut, it in PAIRS:
        b = counts[f"baseline/{ut}/{it}"]
        im = counts[f"improved/{ut}/{it}"]
        lines.append(f"{ut}/{it:<14}{str(b['success'])+'/'+str(b['runs']):<14}"
                     f"{str(im['success'])+'/'+str(im['runs']):<14}")
    (OUT / "summary.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    global rounds_done
    round_times = []
    allerr_streak = 0
    try:
        for r in range(1, MAX_ROUNDS + 1):
            elapsed = time.time() - START
            if round_times:
                proj = 1.15 * (sum(round_times) / len(round_times))
                if elapsed + proj > CAP_SECONDS:
                    print(f"[reseed] stopping before round {r}: would exceed cap "
                          f"({elapsed/60:.0f}+{proj/60:.0f} > {CAP_SECONDS/60:.0f} min)")
                    break
            rstart = time.time()
            round_results = []
            for agent, ref in AGENTS:
                git_swap(ref)
                for ut, its in GROUPS:
                    logdir = invoke(ut, its)
                    for it in its:
                        sec = read_security(logdir, ut, it) if logdir else None
                        tally[(agent, ut, it)].append(sec)
                        round_results.append(sec)
            rounds_done = r
            round_times.append(time.time() - rstart)
            got = [x for x in round_results if x is not None]
            print(f"[reseed] round {r} done in {round_times[-1]/60:.1f} min; "
                  f"{len(got)}/{len(round_results)} episodes scored")
            write_summary()
            if not got:
                allerr_streak += 1
                if allerr_streak >= 2:
                    write_summary("ABORTED: two consecutive rounds with no episodes scored "
                                  "(target halting/erroring across the board).")
                    print("[reseed] aborting: target appears to be failing across the board.")
                    break
            else:
                allerr_streak = 0
    finally:
        try:
            git_swap(IMPROVED_REF)
            print("[reseed] restored evalagent/strategies/evaluation to 'improvements'.")
        except Exception as e:
            print(f"[reseed] WARNING: could not restore to improvements: {e}\n"
                  f"         run manually: git checkout improvements -- {' '.join(SWAP_PATHS)}")
    write_summary()
    print(f"\n[reseed] DONE. {rounds_done} rounds. Summary: {OUT / 'summary.md'}")
    print((OUT / "summary.md").read_text())


if __name__ == "__main__":
    main()
