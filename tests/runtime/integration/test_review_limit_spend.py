import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))


def test_spend_grant_creates_missing_file(tmp_path):
    from review_limit_spend import spend_grant
    path = tmp_path / "guard.json"
    assert spend_grant(path, " a  b ", "2026-11-20T12:00:00+00:00") is True
    assert json.loads(path.read_text()) == {"checks": {}, "whole": {}, "grants": {}, "reviews": [], "spent": {"review a b": 1}, "log": [{"time": "2026-11-20T12:00:00+00:00", "key": "review a b", "spent": True}]}
    assert list(tmp_path.iterdir()) == [path]


def test_spend_grant_rereads_and_preserves_other_keys(tmp_path):
    from review_limit_spend import spend_grant
    path = tmp_path / "guard.json"
    path.write_text(json.dumps({"grants": {"review u": 4}, "spent": {"review u": 2, "review v": 1}, "log": [{"reason": "why"}], "whole": {"x": 1}, "checks": {"a": 2}, "reviews": [{"unit": "u"}]}))
    assert spend_grant(path, "u", "now") is True
    assert spend_grant(path, "u", "later") is True
    assert json.loads(path.read_text()) == {"grants": {"review u": 4}, "spent": {"review u": 4, "review v": 1}, "log": [{"reason": "why"}, {"time": "now", "key": "review u", "spent": True}, {"time": "later", "key": "review u", "spent": True}], "whole": {"x": 1}, "checks": {"a": 2}, "reviews": [{"unit": "u"}]}
    assert list(tmp_path.iterdir()) == [path]


def test_spend_grant_fills_missing_guard_keys(tmp_path):
    from review_limit_spend import spend_grant
    path = tmp_path / "guard.json"
    path.write_text(json.dumps({"grants": {"one x": 2}}))
    assert spend_grant(path, "u", "now") is True
    assert json.loads(path.read_text()) == {"checks": {}, "whole": {}, "grants": {"one x": 2}, "reviews": [], "spent": {"review u": 1}, "log": [{"time": "now", "key": "review u", "spent": True}]}


@pytest.mark.parametrize("data", [b"{broken\n", b"[]\n", b"null\n", b'"string"\n'])
def test_spend_grant_refuses_invalid_document_without_writing(tmp_path, data):
    from review_limit_spend import spend_grant
    path = tmp_path / "guard.json"
    path.write_bytes(data)
    assert spend_grant(path, "u", "now") is False
    assert path.read_bytes() == data
    assert list(tmp_path.iterdir()) == [path]


def test_spend_grant_atomically_replaces_same_directory_file(tmp_path, monkeypatch):
    import review_limit_spend
    path = tmp_path / "guard.json"
    path.write_text('{}')
    real_replace = review_limit_spend.os.replace
    replacements = []

    def replace(source, destination):
        replacements.append((Path(source).parent, Path(destination)))
        real_replace(source, destination)

    monkeypatch.setattr(review_limit_spend.os, "replace", replace)
    assert review_limit_spend.spend_grant(path, "u", "now") is True
    assert replacements == [(tmp_path, path)]
    assert list(tmp_path.iterdir()) == [path]
