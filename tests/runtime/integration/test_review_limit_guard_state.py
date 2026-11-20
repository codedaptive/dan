import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
from review_limit_guard_state import review_state


def test_review_state_missing_file(tmp_path):
    assert review_state(tmp_path / "guard.json", "u") == ([], 0)


@pytest.mark.parametrize("data", ["not json", "[]", "null", "3"])
def test_review_state_invalid_document(tmp_path, data):
    path = tmp_path / "guard.json"
    path.write_text(data)
    assert review_state(path, "u") == ([], 0)


def test_review_state_reads_reviews_and_named_grant(tmp_path):
    path = tmp_path / "guard.json"
    path.write_text(json.dumps({"grants": {"review u": 2, "one tests x": 5}, "reviews": [{"unit": "u", "verdict": "FAIL"}]}))
    assert review_state(path, "u") == ([{"unit": "u", "verdict": "FAIL"}], 2)


@pytest.mark.parametrize(("document", "expected"), [
    ({}, ([], 0)),
    ({"reviews": [{"unit": "u"}]}, ([{"unit": "u"}], 0)),
    ({"grants": {"review u": "2"}}, ([], 2)),
    ({"grants": {"review other": 3}, "reviews": []}, ([], 0)),
])
def test_review_state_missing_parts_and_other_units(tmp_path, document, expected):
    path = tmp_path / "guard.json"
    path.write_text(json.dumps(document))
    assert review_state(path, "u") == expected
