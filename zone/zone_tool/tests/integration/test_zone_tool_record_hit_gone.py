import json

import pytest

from zone_tool.record_hit import record_hit
from zone_tool.record_path import record_path


@pytest.fixture
def repo(tmp_path, monkeypatch, patch_zt):
    for name in ("CODETEAM_KINDS_BY_NAME", "CODETEAM_LANDING", "CODETEAM_BUILDQ_TICKET", "ZONE_KEY_DIRS",
                 "ZONE_HASH_IGNORE", "CODETEAM_TEST_GROUP", "GROUP"):
        monkeypatch.delenv(name, raising=False)
    patch_zt("snapshot", lambda root: ("tree", []))
    patch_zt("code_hash", lambda root, scope, snap: "h")
    patch_zt("git_dir", lambda root: tmp_path)
    (tmp_path / "pk/A").mkdir(parents=True)
    record_path(tmp_path, "one pk/A").write_text(json.dumps({
        "key": "one pk/A", "result": "FAIL", "time": "2026-11-06T10:00:00+00:00",
        "salt": "salt", "command": "test command", "hash": "h", "tail": ["FAIL pk/A/test_a.py (exit 1)"],
    }))
    return tmp_path


def test_deleted_failure_does_not_answer_from_record(repo):
    assert record_hit(repo, "one pk/A", "salt", None, "test command")[0] is None


def test_existing_failure_answers_from_record(repo):
    (repo / "pk/A/test_a.py").write_text("test")
    assert record_hit(repo, "one pk/A", "salt", None, "test command")[0] == {
        "key": "one pk/A", "result": "FAIL", "time": "2026-11-06T10:00:00+00:00",
        "salt": "salt", "command": "test command", "hash": "h", "tail": ["FAIL pk/A/test_a.py (exit 1)"],
    }
