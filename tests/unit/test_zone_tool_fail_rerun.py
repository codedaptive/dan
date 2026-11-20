import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
SALT = "salt"
COMMAND = "test command"


@pytest.fixture(scope="module")
def zt():
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader("zone_tool_fail_rerun", str(ROOT / "bin" / "zone-tool"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = previous


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for name in ("CODETEAM_KINDS_BY_NAME", "CODETEAM_LANDING", "CODETEAM_BUILDQ_TICKET", "ZONE_KEY_DIRS",
                 "ZONE_HASH_IGNORE", "CODETEAM_TEST_GROUP", "GROUP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ZONE_CHECK", "0")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "pk/A").mkdir(parents=True)
    (tmp_path / "pk/A/test_a.py").write_text("test")
    subprocess.run(["git", "-C", str(tmp_path), "add", "pk/A/test_a.py"], check=True)
    return tmp_path


def write_record(zt, root, key, result, time="2026-11-06T10:00:00+00:00"):
    record = {
        "key": key, "result": result, "time": time, "salt": SALT, "command": COMMAND,
        "hash": zt.code_hash(root, None, zt.snapshot(root)), "tail": ["FAIL pk/A/test_a.py (exit 1)"],
    }
    zt.record_path(root, key).write_text(json.dumps(record))
    return record


def test_failing_file_run_does_not_answer_from_record(zt, repo):
    key = "one pk/A/test_a.py"
    write_record(zt, repo, key, "FAIL")
    assert zt.record_hit(repo, key, SALT, None, COMMAND)[0] is None


def test_filtered_failing_run_does_not_answer_from_record(zt, repo):
    key = "one pk/A pytest-addopts=-k x"
    write_record(zt, repo, key, "FAIL")
    assert zt.record_hit(repo, key, SALT, None, COMMAND)[0] is None


def test_locked_whole_folder_failure_still_answers(zt, repo):
    key = "one pk/A"
    record = write_record(zt, repo, key, "FAIL")
    assert zt.record_hit(repo, key, SALT, None, COMMAND)[0] == record


def test_unlocked_whole_folder_failure_does_not_answer(zt, repo):
    key = "one pk/A"
    write_record(zt, repo, key, "FAIL")
    write_record(zt, repo, "one pk/A/test_a.py", "PASS", "2026-11-06T10:05:00+00:00")
    assert zt.record_hit(repo, key, SALT, None, COMMAND)[0] is None


def test_passing_file_record_still_answers(zt, repo):
    key = "one pk/A/test_a.py"
    record = write_record(zt, repo, key, "PASS")
    assert zt.record_hit(repo, key, SALT, None, COMMAND)[0] == record


def test_failure_without_dir_still_answers(zt, repo):
    key = "suite"
    record = write_record(zt, repo, key, "FAIL")
    assert zt.record_hit(repo, key, SALT, None, COMMAND)[0] == record
