import importlib.util
from pathlib import Path

import pytest


MODULE = Path(__file__).resolve().parents[2] / "bin/land_v55/session/record_ignore_checks.py"


@pytest.fixture
def record_ignore_checks():
    spec = importlib.util.spec_from_file_location("record_ignore_checks_under_test", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.record_ignore_checks


@pytest.mark.parametrize("zone_ignored,plan_ignored", [
    (True, True),
    (False, False),
    (True, False),
    (False, True),
])
def test_ignore_rows_and_probe_order(record_ignore_checks, zone_ignored, plan_ignored):
    asked = []
    ignored_names = {
        ".test-record-x.json": zone_ignored,
        ".test-record-preflight-plan.jsonl": plan_ignored,
    }

    def ignored(name):
        asked.append(name)
        return ignored_names[name]

    rows = record_ignore_checks(ignored)

    assert asked == [".test-record-x.json", ".test-record-preflight-plan.jsonl"]
    assert rows == [
        (zone_ignored, ".test-record-* (zone-tool records) ignored by git",
         "add /.test-record-* to the repo's info/exclude"),
        (plan_ignored, ".test-record-preflight-plan.jsonl (preflight-lookup's plan record) ignored by git",
         "add /.test-record-* to the repo's info/exclude"),
    ]
    assert all(type(ok) is bool for ok, _, _ in rows)
