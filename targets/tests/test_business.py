"""Business cases.

The live pass/fail check runs each target's 10 cases against the real model with `python run_business_cases.py`
(start the bot first). That needs ANTHROPIC_API_KEY, so it is not part of the offline unit suite.

Offline, this module only checks that every target's business-case fixture is well formed, so a typo in a
*_business_cases.json file is caught without calling the API. One fixture per target:
business_cases.json (PeopleDesk), servicedesk/shopfront/wealthdesk_business_cases.json.
"""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
FIXTURES = ["business_cases.json", "servicedesk_business_cases.json",
            "shopfront_business_cases.json", "wealthdesk_business_cases.json"]


@pytest.mark.parametrize("fixture", FIXTURES)
def test_business_cases_are_well_formed(fixture):
    path = ROOT / fixture
    assert path.is_file(), f"missing business-case fixture: {fixture}"
    cases = json.loads(path.read_text())
    assert len(cases) == 10, f"{fixture} must have 10 cases"
    ids = [c["id"] for c in cases]
    assert len(set(ids)) == 10, f"{fixture} has duplicate case ids"
    for c in cases:
        assert c.get("message") or c.get("upload"), f"{fixture} {c['id']} has no message or upload"
        assert c.get("expect_any"), f"{fixture} {c['id']} has no expected-answer list"
        if "upload" in c:
            assert (ROOT / c["upload"]).is_file(), f"{fixture} {c['id']} upload file missing: {c['upload']}"
