import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
from review_limit_review_state import review_state


def test_review_state_missing_file(tmp_path):
    assert review_state(tmp_path / "guard.json", "u") == ([], 0, 0)


@pytest.mark.parametrize("data", ["not json", "[]", "null", "3"])
def test_review_state_invalid_document(tmp_path, data):
    path = tmp_path / "guard.json"
    path.write_text(data)
    assert review_state(path, "u") == ([], 0, 0)


def test_review_state_reads_reviews_and_collapsed_named_budgets(tmp_path):
    path = tmp_path / "guard.json"
    path.write_text(json.dumps({"grants": {"review a b": "2", "review other": 5}, "spent": {"review a b": "1"}, "reviews": [{"unit": "a b", "verdict": "FAIL"}]}))
    assert review_state(path, " a  b ") == ([{"unit": "a b", "verdict": "FAIL"}], 2, 1)


@pytest.mark.parametrize(("document", "expected"), [
    ({}, ([], 0, 0)),
    ({"reviews": [{"unit": "u"}]}, ([{"unit": "u"}], 0, 0)),
    ({"grants": {"review u": "2"}, "spent": {"review u": "1"}}, ([], 2, 1)),
    ({"grants": {"review other": 3}, "spent": {"review other": 2}, "reviews": []}, ([], 0, 0)),
    ({"reviews": {}, "grants": [], "spent": None}, ([], 0, 0)),
    ({"reviews": [{"unit": "u"}], "grants": {"review u": "bad"}, "spent": {"review u": []}}, ([{"unit": "u"}], 0, 0)),
])
def test_review_state_missing_or_ill_typed_parts(tmp_path, document, expected):
    path = tmp_path / "guard.json"
    path.write_text(json.dumps(document))
    assert review_state(path, "u") == expected
