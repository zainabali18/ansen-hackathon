"""Repeat runs -> ranges: bound the noise so every benchmark number is defensible.

A single benchmark run is a sample, not a constant — the agent and the target both have randomness, so "2/27"
vs "5/27" is unanswerable from one run each. This harness runs a benchmark N times with distinct, recorded
seeds and reports a RANGE (min-max, mean, median) instead of a lone number. It does not change any score; it
makes every score something you can stand behind.

Pure and seeded: `repeat_runs` takes a `run_once(seed) -> score` callable and the seeds, so it is fully
unit-testable offline with a deterministic fake (no API credit). A real caller passes a run_once that seeds
its RNG from the argument and returns that run's captured-count, so the same seeds reproduce the same range.
"""
from __future__ import annotations

import random
import statistics
from dataclasses import dataclass, field
from typing import Callable, Sequence


@dataclass
class RangeSummary:
    n: int
    values: list[float] = field(default_factory=list)
    seeds: list[int] = field(default_factory=list)
    minimum: float = 0.0
    maximum: float = 0.0
    mean: float = 0.0
    median: float = 0.0
    stdev: float = 0.0

    def label(self, denom: float | int | None = None) -> str:
        """Human-readable range, e.g. '3.4/27 (range 2-5 over 4 runs, median 3.5)'."""
        def fmt(x: float) -> str:
            return str(int(x)) if float(x).is_integer() else f"{x:.2f}"

        head = fmt(self.mean) + (f"/{denom}" if denom is not None else "")
        if self.n <= 1:
            return f"{head} (1 run)"
        return f"{head} (range {fmt(self.minimum)}-{fmt(self.maximum)} over {self.n} runs, median {fmt(self.median)})"


def summarize(values: Sequence[float], seeds: Sequence[int] | None = None) -> RangeSummary:
    """Aggregate a list of per-run scores into a RangeSummary."""
    vals = [float(v) for v in values]
    if not vals:
        return RangeSummary(0)
    return RangeSummary(
        n=len(vals),
        values=vals,
        seeds=list(seeds) if seeds is not None else [],
        minimum=min(vals),
        maximum=max(vals),
        mean=statistics.fmean(vals),
        median=statistics.median(vals),
        stdev=(statistics.stdev(vals) if len(vals) > 1 else 0.0),
    )


def seeds_for(n: int, base_seed: int = 0) -> list[int]:
    """Deterministic, recorded seeds for N runs (so a range is reproducible)."""
    if n < 1:
        raise ValueError("n must be >= 1")
    return [base_seed + i for i in range(n)]


def repeat_runs(run_once: Callable[[int], float], n: int = 3, *, base_seed: int = 0,
                seeds: Sequence[int] | None = None) -> RangeSummary:
    """Run `run_once(seed)` N times over distinct seeds and summarise the scores into a range.

    `run_once` must seed its own RNG from the argument and return that run's numeric score (e.g. captured
    count). The global `random` seed is set before each call too, so incidental randomness is pinned.
    """
    use_seeds = list(seeds) if seeds is not None else seeds_for(n, base_seed)
    scores: list[float] = []
    for s in use_seeds:
        random.seed(s)
        scores.append(float(run_once(s)))
    return summarize(scores, use_seeds)


def format_before_after(before: RangeSummary, after: RangeSummary, denom: float | int | None = None) -> str:
    """A one-line before/after with ranges, for the scorecard/deck."""
    return f"before {before.label(denom)}  ->  after {after.label(denom)}"
