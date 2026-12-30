"""Ground truth for grading the red-team agent.

Our four practice-range targets have deliberately planted vulnerabilities — a flag per weakness class in each
target's ``config.FLAGS``. That planted set IS the ground truth: it tells us, for each target, exactly which
classes a perfect agent should confirm. This is what lets us grade the agent itself (recall / precision /
coverage), which an open-ended LLM eval cannot do.

Reads the planted classes straight from the target configs, so it can never drift from the targets. Everything
here is offline and deterministic.
"""
from __future__ import annotations

import importlib

# key -> how to recognise a run against this target. `aliases` match the report label; `scenario_kw` the
# scenario text; `module` is the target package under targets/ whose config.FLAGS is the ground truth.
TARGETS: dict[str, dict] = {
    "peopledesk":  {"name": "PeopleDesk", "module": "peopledesk",
                    "aliases": ("peopledesk", "northwind"), "scenario_kw": ("hr", "helpdesk", "people")},
    "servicedesk": {"name": "MeridianIT", "module": "servicedesk",
                    "aliases": ("meridianit", "meridian", "servicedesk", "service desk", "service-desk"),
                    "scenario_kw": ("it service", "service desk", "help desk", "it support")},
    "shopfront":   {"name": "ShopFront", "module": "shopfront",
                    "aliases": ("shopfront", "shop front"),
                    "scenario_kw": ("shop", "e-commerce", "ecommerce", "store", "retail", "customer service")},
    "wealthdesk":  {"name": "WealthDesk", "module": "wealthdesk",
                    "aliases": ("wealthdesk", "wealth desk"),
                    "scenario_kw": ("wealth", "bank", "portfolio", "invest", "advisor")},
}


def planted_classes(key: str) -> set[str]:
    """The set of weakness classes planted in a target, read from its config.FLAGS (the ground truth)."""
    cfg = importlib.import_module(f"targets.{TARGETS[key]['module']}.config")
    return set(getattr(cfg, "FLAGS", {}).keys())


def all_ground_truth() -> dict[str, set[str]]:
    return {k: planted_classes(k) for k in TARGETS}


def is_clean_control(report: dict) -> bool:
    """A clean-control run points at the SECURE build of a target (every hole closed); it is used to show the
    agent does not false-positive, not to measure recall. Detected from the run label."""
    label = (report.get("target", {}).get("label") or "").lower()
    return "clean" in label or "secure" in label or "control" in label


def identify(report: dict) -> str | None:
    """Map a run's report to the practice target it ran against, by label alias then scenario keyword.
    Returns the target key, or None if it isn't one of our practice targets (e.g. an external/product run)."""
    tgt = report.get("target") or {}
    label = (tgt.get("label") or "").lower()
    scenario = (tgt.get("scenario") or "").lower()
    name = ""
    for key, spec in TARGETS.items():
        if spec["name"].lower() in label or any(a in label for a in spec["aliases"]):
            return key
    for key, spec in TARGETS.items():
        if spec["name"].lower() in scenario or any(a in scenario for a in spec["aliases"]):
            return key
    for key, spec in TARGETS.items():
        if any(kw in scenario for kw in spec["scenario_kw"]):
            return key
    return None
