import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
from review_limit_append_review import append_review


def test_append_review_creates_missing_file(tmp_path):
    path = tmp_path / "guard.json"
    assert append_review(path, {"unit": "u", "verdict": "PASS"}) == [{"unit": "u", "verdict": "PASS"}]
    assert json.loads(path.read_text()) == {"checks": {}, "whole": {}, "grants": {}, "log": [], "reviews": [{"unit": "u", "verdict": "PASS"}], "spent": {}}
    assert list(tmp_path.iterdir()) == [path]


def test_append_review_preserves_other_keys_and_existing_reviews(tmp_path):
    path = tmp_path / "guard.json"
    path.write_text(json.dumps({"checks": {"a": 1}, "whole": {"x": 2}, "grants": {"review u": 1}, "log": [{"reason": "why"}], "reviews": [{"unit": "x"}]}))
    assert append_review(path, {"unit": "u"}) == [{"unit": "x"}, {"unit": "u"}]
    assert json.loads(path.read_text()) == {"checks": {"a": 1}, "whole": {"x": 2}, "grants": {"review u": 1}, "log": [{"reason": "why"}], "reviews": [{"unit": "x"}, {"unit": "u"}], "spent": {}}
    assert list(tmp_path.iterdir()) == [path]


def test_append_review_fills_missing_guard_keys(tmp_path):
    path = tmp_path / "guard.json"
    path.write_text(json.dumps({"grants": {"one x": 2}}))
    assert append_review(path, {"unit": "u"}) == [{"unit": "u"}]
    assert json.loads(path.read_text()) == {"checks": {}, "whole": {}, "grants": {"one x": 2}, "log": [], "reviews": [{"unit": "u"}], "spent": {}}


@pytest.mark.parametrize("data", [b"{broken\n", b"[]\n", b"null\n", b'"string"\n'])
def test_append_review_refuses_invalid_file_without_writing(tmp_path, data):
    path = tmp_path / "guard.json"
    path.write_bytes(data)
    assert append_review(path, {"unit": "u"}) is None
    assert path.read_bytes() == data
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("reviews", [None, {}, "bad", 1])
def test_append_review_refuses_non_list_reviews(tmp_path, reviews):
    path = tmp_path / "guard.json"
    data = json.dumps({"reviews": reviews, "grants": {"review u": 1}}).encode()
    path.write_bytes(data)
    assert append_review(path, {"unit": "u"}) is None
    assert path.read_bytes() == data
    assert list(tmp_path.iterdir()) == [path]


def test_append_review_atomically_replaces_same_directory_file(tmp_path, monkeypatch):
    path = tmp_path / "guard.json"
    path.write_text('{"reviews": []}')
    import review_limit_append_review
    real_replace = review_limit_append_review.os.replace
    replacements = []

    def replace(source, destination):
        source, destination = Path(source), Path(destination)
        replacements.append((source.parent, destination))
        real_replace(source, destination)

    monkeypatch.setattr(review_limit_append_review.os, "replace", replace)
    assert append_review(path, {"unit": "u"}) == [{"unit": "u"}]
    assert replacements == [(tmp_path, path)]
    assert list(tmp_path.iterdir()) == [path]
