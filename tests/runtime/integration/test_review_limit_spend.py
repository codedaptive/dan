import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))


def test_spend_grant_missing_file_has_no_grant_and_creates_nothing(tmp_path):
    from review_limit_spend import spend_grant
    path = tmp_path / "guard.json"
    assert spend_grant(path, "u", "now") is False
    assert list(tmp_path.iterdir()) == []


def test_spend_grant_rereads_and_preserves_other_keys(tmp_path):
    from review_limit_spend import spend_grant
    path = tmp_path / "guard.json"
    path.write_text(json.dumps({"grants": {"review u": 4}, "spent": {"review u": 2, "review v": 1}, "log": [{"reason": "why"}], "whole": {"x": 1}, "checks": {"a": 2}, "reviews": [{"unit": "u"}]}))
    assert spend_grant(path, "u", "now") is True
    assert spend_grant(path, "u", "later") is True
    expected = {"grants": {"review u": 4}, "spent": {"review u": 4, "review v": 1}, "log": [{"reason": "why"}, {"time": "now", "key": "review u", "spent": True}, {"time": "later", "key": "review u", "spent": True}], "whole": {"x": 1}, "checks": {"a": 2}, "reviews": [{"unit": "u"}]}
    assert json.loads(path.read_text()) == expected
    before = path.read_bytes()
    assert spend_grant(path, "u", "last") is False
    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]


def test_spend_grant_fills_missing_guard_keys_and_collapses_unit(tmp_path):
    from review_limit_spend import spend_grant
    path = tmp_path / "guard.json"
    path.write_text(json.dumps({"grants": {"one x": 2, "review a b": 1}}))
    assert spend_grant(path, " a  b ", "2026-11-20T12:00:00+00:00") is True
    assert json.loads(path.read_text()) == {"checks": {}, "whole": {}, "grants": {"one x": 2, "review a b": 1}, "reviews": [], "spent": {"review a b": 1}, "log": [{"time": "2026-11-20T12:00:00+00:00", "key": "review a b", "spent": True}]}


@pytest.mark.parametrize("document", [
    {"grants": {"one x": 2}},
    {"grants": {"review u": 0}},
    {"grants": {"review u": 2}, "spent": {"review u": 2}},
    {"grants": {"review u": 1}, "spent": {"review u": 3}},
    {"grants": {"review other": 1}},
    {"grants": {"review u": "bad"}},
    {"grants": {"review u": 1}, "spent": {"review u": "x"}},
    {"grants": [1]},
])
def test_spend_grant_refuses_without_unused_grant(tmp_path, document):
    from review_limit_spend import spend_grant
    path = tmp_path / "guard.json"
    data = json.dumps(document).encode()
    path.write_bytes(data)
    assert spend_grant(path, "u", "now") is False
    assert path.read_bytes() == data
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("data", [b"{broken\n", b"[]\n", b"null\n", b'"string"\n', b'{"grants": {"review u": 1}, "spent": []}\n'])
def test_spend_grant_refuses_invalid_document_without_writing(tmp_path, data):
    from review_limit_spend import spend_grant
    path = tmp_path / "guard.json"
    path.write_bytes(data)
    assert spend_grant(path, "u", "now") is False
    assert path.read_bytes() == data
    assert list(tmp_path.iterdir()) == [path]


def _fail(*args, **kwargs):
    raise OSError("disk full")


@pytest.mark.parametrize("target", ["os.replace", "tempfile.mkstemp"])
def test_spend_grant_write_failure_returns_false_and_leaves_file(tmp_path, monkeypatch, target):
    # A spend that cannot be written must read as not spent, so the hook refuses the review
    # instead of letting it past the limit unrecorded.
    import review_limit_spend
    path = tmp_path / "guard.json"
    data = b'{"grants": {"review u": 1}}'
    path.write_bytes(data)
    module, name = target.split(".")
    monkeypatch.setattr(getattr(review_limit_spend, module), name, _fail)
    assert review_limit_spend.spend_grant(path, "u", "now") is False
    assert path.read_bytes() == data
    assert list(tmp_path.iterdir()) == [path]


def test_spend_grant_atomically_replaces_same_directory_file(tmp_path, monkeypatch):
    import review_limit_spend
    path = tmp_path / "guard.json"
    path.write_text('{"grants": {"review u": 1}}')
    real_replace = review_limit_spend.os.replace
    replacements = []

    def replace(source, destination):
        replacements.append((Path(source).parent, Path(destination)))
        real_replace(source, destination)

    monkeypatch.setattr(review_limit_spend.os, "replace", replace)
    assert review_limit_spend.spend_grant(path, "u", "now") is True
    assert replacements == [(tmp_path, path)]
    assert list(tmp_path.iterdir()) == [path]
