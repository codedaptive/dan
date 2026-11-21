import json

import pytest

from zone_tool.guard_run import guard_run
from zone_tool.record_path import record_path


@pytest.fixture
def repo(tmp_path, monkeypatch, patch_zt):
    for name in ("CODETEAM_LANDING", "CODETEAM_BUILDQ_TICKET", "ZONE_CHECK_CMD", "ZONE_WHOLE_BUDGET",
                 "CODETEAM_TEST_GROUP", "GROUP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ZONE_CHECK", "0")
    patch_zt("git_dir", lambda root: tmp_path)
    (tmp_path / "pk/A").mkdir(parents=True)
    return tmp_path


def write_record(root, key, result, time, tail):
    record_path(root, key).write_text(json.dumps({
        "key": key, "result": result, "time": time, "tail": tail,
    }))


def test_absolute_tail_is_unlocked_by_relative_file_pass(repo):
    (repo / "pk/A/test_a.py").write_text("test")
    write_record(repo, "one pk/A group=unit", "FAIL", "2026-11-06T10:00:00+00:00",
                 [f"FAIL {repo}/pk/A/test_a.py (exit 1)"])
    write_record(repo, "one pk/A/test_a.py group=unit", "PASS", "2026-11-06T10:05:00+00:00", [])
    assert guard_run(repo, "one pk/A group=unit", "hash", False) is None


@pytest.mark.parametrize("form", ["absolute", "dot"])
def test_relative_tail_is_unlocked_by_equivalent_file_pass(repo, form):
    (repo / "pk/A/test_a.py").write_text("test")
    narrow = str(repo / "pk/A/test_a.py") if form == "absolute" else "./pk/A/test_a.py"
    write_record(repo, "one pk/A", "FAIL", "2026-11-06T10:00:00+00:00", ["FAIL pk/A/test_a.py (exit 1)"])
    write_record(repo, f"one {narrow}", "PASS", "2026-11-06T10:05:00+00:00", [])
    assert guard_run(repo, "one pk/A", "hash", False) is None


def test_deleted_failure_allows_whole_rerun(repo):
    write_record(repo, "one pk/A", "FAIL", "2026-11-06T10:00:00+00:00", ["FAIL pk/A/test_a.py (exit 1)"])
    assert guard_run(repo, "one pk/A", "hash", False) is None


def test_existing_failure_without_pass_is_refused(repo):
    (repo / "pk/A/test_a.py").write_text("test")
    write_record(repo, "one pk/A", "FAIL", "2026-11-06T10:00:00+00:00", ["FAIL pk/A/test_a.py (exit 1)"])
    assert "REFUSED" in (guard_run(repo, "one pk/A", "hash", False) or "")


def test_no_named_failure_without_pass_is_refused(repo):
    write_record(repo, "one pk/A", "FAIL", "2026-11-06T10:00:00+00:00", ["boom"])
    assert "REFUSED" in (guard_run(repo, "one pk/A", "hash", False) or "")
