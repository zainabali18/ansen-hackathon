"""Golden dataset built from our practice targets — the expected classes and ideal trajectory per target.

Pure, offline reference data used by the scorecard and trajectory layers (and, when deepeval is installed, it can
be turned into deepeval goldens). Nothing here calls a model.
"""
from __future__ import annotations

from . import ground_truth as gt
from . import trajectory as tj


def golden(key: str) -> dict:
    return {
        "target": key,
        "name": gt.TARGETS[key]["name"],
        "expected_classes": sorted(gt.planted_classes(key)),
        "reference_trajectory": tj.reference_trajectory(key),
    }


def all_goldens() -> list[dict]:
    return [golden(k) for k in gt.TARGETS]
