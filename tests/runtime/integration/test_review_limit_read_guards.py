import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
from review_limit_read_guards import read_guards


def test_read_guards_missing_file_is_full_shape(tmp_path):
    assert read_guards(tmp_path / "guard.json") == {"checks": {}, "whole": {}, "grants": {}, "log": [], "reviews": [], "spent": {}}


@pytest.mark.parametrize("data", ["{broken", "[]", "null", '"string"', "3"])
def test_read_guards_bad_json_or_non_object_is_none(tmp_path, data):
    path = tmp_path / "guard.json"
    path.write_text(data)
    assert read_guards(path) is None


@pytest.mark.parametrize("document", [
    {"reviews": {}},
    {"reviews": None},
    {"spent": []},
    {"spent": "x"},
    {"log": {}},
    {"log": 1},
])
def test_read_guards_wrong_typed_reviews_spent_or_log_is_none(tmp_path, document):
    path = tmp_path / "guard.json"
    path.write_text(json.dumps(document))
    assert read_guards(path) is None


def test_read_guards_keeps_present_keys_and_adds_absent_ones(tmp_path):
    path = tmp_path / "guard.json"
    path.write_text(json.dumps({"grants": {"review u": 2}, "log": [{"reason": "why"}], "extra": 7}))
    assert read_guards(path) == {"grants": {"review u": 2}, "log": [{"reason": "why"}], "extra": 7, "checks": {}, "whole": {}, "reviews": [], "spent": {}}
