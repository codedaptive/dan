"""Contracts for parsing one sent-back record. A whole record, a non-JSON or unreadable one and a malformed top level
are zone/tests/integration/test_land_v55_sent_back_records_rounds.py's, through sent_back_records."""
import importlib
import json
import sys

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_record_unit")


@pytest.fixture
def record():
    return {"change_id": "alpha", "commit_id": "c2", "zone": "app",
            "findings": [{"where": "b:2", "severity": 1, "what": "second"}],
            "time": "later", "previous_approval": None}


def test_missing_record_returns_none(tmp_path):
    assert cl.sent_back_record(tmp_path / "record.json") is None


@pytest.mark.parametrize("earlier", [
    None, {}, "bad", [None], ["bad"], [{}],
    [{"commit_id": 1, "zone": "app", "findings": []}],
    [{"commit_id": "c", "zone": 1, "findings": []}],
    [{"commit_id": "c", "zone": "app"}],
    [{"commit_id": "c", "zone": "app", "findings": {}}],
    [{"commit_id": "c", "zone": "app", "findings": ["bad"]}],
    [{"commit_id": "c", "zone": "app", "findings": [{"where": 1, "severity": 2, "what": "x"}]}],
    [{"commit_id": "c", "zone": "app", "findings": [{"where": "x", "what": "x"}]}],
    [{"commit_id": "c", "zone": "app", "findings": [{"where": "x", "severity": 2, "what": 1}]}],
    [{"commit_id": "c", "zone": "app", "findings": []}, None],
])
def test_bad_earlier_returns_none(tmp_path, record, earlier):
    record["earlier"] = earlier
    path = tmp_path / "record.json"
    path.write_text(json.dumps(record))
    assert cl.sent_back_record(path) is None


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
