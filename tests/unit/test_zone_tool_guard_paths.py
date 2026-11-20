import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))


@pytest.fixture(scope="module")
def zt():
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader("zone_tool_guard_paths", str(ROOT / "bin" / "zone-tool"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = previous


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for name in ("CODETEAM_LANDING", "CODETEAM_BUILDQ_TICKET", "ZONE_CHECK_CMD", "ZONE_WHOLE_BUDGET",
                 "CODETEAM_TEST_GROUP", "GROUP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ZONE_CHECK", "0")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "pk/A").mkdir(parents=True)
    return tmp_path


def write_record(zt, root, key, result, time, tail):
    zt.record_path(root, key).write_text(json.dumps({
        "key": key, "result": result, "time": time, "tail": tail,
    }))


def test_absolute_tail_is_unlocked_by_relative_file_pass(zt, repo):
    (repo / "pk/A/test_a.py").write_text("test")
    write_record(zt, repo, "one pk/A group=unit", "FAIL", "2026-11-06T10:00:00+00:00",
                 [f"FAIL {repo}/pk/A/test_a.py (exit 1)"])
    write_record(zt, repo, "one pk/A/test_a.py group=unit", "PASS", "2026-11-06T10:05:00+00:00", [])
    assert zt.guard_run(repo, "one pk/A group=unit", "hash", False) is None


@pytest.mark.parametrize("form", ["absolute", "dot"])
def test_relative_tail_is_unlocked_by_equivalent_file_pass(zt, repo, form):
    (repo / "pk/A/test_a.py").write_text("test")
    narrow = str(repo / "pk/A/test_a.py") if form == "absolute" else "./pk/A/test_a.py"
    write_record(zt, repo, "one pk/A", "FAIL", "2026-11-06T10:00:00+00:00", ["FAIL pk/A/test_a.py (exit 1)"])
    write_record(zt, repo, f"one {narrow}", "PASS", "2026-11-06T10:05:00+00:00", [])
    assert zt.guard_run(repo, "one pk/A", "hash", False) is None


def test_deleted_failure_allows_whole_rerun(zt, repo):
    write_record(zt, repo, "one pk/A", "FAIL", "2026-11-06T10:00:00+00:00", ["FAIL pk/A/test_a.py (exit 1)"])
    assert zt.guard_run(repo, "one pk/A", "hash", False) is None


def test_existing_failure_without_pass_is_refused(zt, repo):
    (repo / "pk/A/test_a.py").write_text("test")
    write_record(zt, repo, "one pk/A", "FAIL", "2026-11-06T10:00:00+00:00", ["FAIL pk/A/test_a.py (exit 1)"])
    assert "REFUSED" in (zt.guard_run(repo, "one pk/A", "hash", False) or "")


def test_no_named_failure_without_pass_is_refused(zt, repo):
    write_record(zt, repo, "one pk/A", "FAIL", "2026-11-06T10:00:00+00:00", ["boom"])
    assert "REFUSED" in (zt.guard_run(repo, "one pk/A", "hash", False) or "")
