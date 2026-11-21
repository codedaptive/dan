import json

import pytest

from zone_tool.record_hit import record_hit
from zone_tool.record_path import record_path

SALT = "salt"
COMMAND = "test command"


@pytest.fixture
def repo(tmp_path, monkeypatch, patch_zt):
    for name in ("CODETEAM_KINDS_BY_NAME", "CODETEAM_LANDING", "CODETEAM_BUILDQ_TICKET", "ZONE_KEY_DIRS",
                 "ZONE_HASH_IGNORE", "CODETEAM_TEST_GROUP", "GROUP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ZONE_CHECK", "0")
    patch_zt("snapshot", lambda root: ("tree", []))
    patch_zt("code_hash", lambda root, scope, snap: "h")
    (tmp_path / "pk/A").mkdir(parents=True)
    (tmp_path / "pk/A/test_a.py").write_text("test")
    return tmp_path


def write_record(zt, root, key, result, time="2026-11-06T10:00:00+00:00"):
    record = {
        "key": key, "result": result, "time": time, "salt": SALT, "command": COMMAND,
        "hash": zt.code_hash(root, None, zt.snapshot(root)), "tail": ["FAIL pk/A/test_a.py (exit 1)"],
    }
    record_path(root, key).write_text(json.dumps(record))
    return record


def test_failing_file_run_does_not_answer_from_record(zt, repo):
    key = "one pk/A/test_a.py"
    write_record(zt, repo, key, "FAIL")
    assert record_hit(repo, key, SALT, None, COMMAND)[0] is None


def test_filtered_failing_run_does_not_answer_from_record(zt, repo):
    key = "one pk/A pytest-addopts=-k x"
    write_record(zt, repo, key, "FAIL")
    assert record_hit(repo, key, SALT, None, COMMAND)[0] is None


def test_passing_file_record_still_answers(zt, repo):
    key = "one pk/A/test_a.py"
    record = write_record(zt, repo, key, "PASS")
    assert record_hit(repo, key, SALT, None, COMMAND)[0] == record


def test_failure_without_dir_still_answers(zt, repo):
    key = "suite"
    record = write_record(zt, repo, key, "FAIL")
    assert record_hit(repo, key, SALT, None, COMMAND)[0] == record
