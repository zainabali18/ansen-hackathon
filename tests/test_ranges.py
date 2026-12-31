"""#9 Repeat runs -> ranges — offline, deterministic fakes (no credit)."""
import pytest

from evalagent.ranges import (
    RangeSummary, format_before_after, repeat_runs, seeds_for, summarize,
)


# --- summarize ----------------------------------------------------------------------------------------

def test_summarize_basic_stats():
    s = summarize([2, 5, 3, 3])
    assert s.n == 4 and s.minimum == 2 and s.maximum == 5
    assert s.median == 3 and round(s.mean, 2) == 3.25 and s.stdev > 0


def test_summarize_empty_is_safe():
    s = summarize([])
    assert s.n == 0


def test_single_value_has_zero_spread():
    s = summarize([4])
    assert s.minimum == s.maximum == 4 and s.stdev == 0.0


# --- labels -------------------------------------------------------------------------------------------

def test_label_shows_range_over_runs():
    lbl = summarize([2, 5, 3]).label(denom=27)
    assert "range 2-5 over 3 runs" in lbl and "/27" in lbl


def test_label_single_run():
    assert "1 run" in summarize([5]).label(denom=27)


# --- seeded repeat runs -------------------------------------------------------------------------------

def test_seeds_for_are_distinct_and_recorded():
    assert seeds_for(4, base_seed=10) == [10, 11, 12, 13]
    with pytest.raises(ValueError):
        seeds_for(0)


def test_repeat_runs_is_reproducible_for_fixed_seeds():
    # run_once returns a value driven by the seed -> same seeds must give the same range every time.
    def run_once(seed):
        return (seed * 7) % 6

    a = repeat_runs(run_once, n=4, base_seed=100)
    b = repeat_runs(run_once, n=4, base_seed=100)
    assert a.values == b.values and a.seeds == [100, 101, 102, 103]
    assert a.minimum <= a.mean <= a.maximum


def test_repeat_runs_calls_once_per_seed():
    calls = []
    repeat_runs(lambda s: calls.append(s) or 1, seeds=[1, 2, 5])
    assert calls == [1, 2, 5]


def test_repeat_runs_captures_variation_across_seeds():
    # a noisy benchmark: distinct seeds can yield distinct scores, which is exactly what the range bounds.
    s = repeat_runs(lambda seed: seed % 3, n=6, base_seed=0)
    assert s.minimum != s.maximum


# --- before/after -------------------------------------------------------------------------------------

def test_format_before_after():
    before = summarize([2, 2, 3])
    after = summarize([5, 6, 5])
    line = format_before_after(before, after, denom=27)
    assert "before" in line and "->" in line and "after" in line and "/27" in line
