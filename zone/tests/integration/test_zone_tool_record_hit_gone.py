import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "share"))


@pytest.fixture(scope="module")
def zt():
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader("zone_tool_record_hit_gone", str(ROOT / "bin" / "zone-tool"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = previous


@pytest.fixture
def repo(tmp_path, monkeypatch, zt):
    for name in ("CODETEAM_KINDS_BY_NAME", "CODETEAM_LANDING", "CODETEAM_BUILDQ_TICKET", "ZONE_KEY_DIRS",
                 "ZONE_HASH_IGNORE", "CODETEAM_TEST_GROUP", "GROUP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(zt, "snapshot", lambda root: ("tree", []))
    monkeypatch.setattr(zt, "code_hash", lambda root, scope, snap: "h")
    monkeypatch.setattr(zt, "git_dir", lambda root: tmp_path)
    (tmp_path / "pk/A").mkdir(parents=True)
    zt.record_path(tmp_path, "one pk/A").write_text(json.dumps({
        "key": "one pk/A", "result": "FAIL", "time": "2026-11-06T10:00:00+00:00",
        "salt": "salt", "command": "test command", "hash": "h", "tail": ["FAIL pk/A/test_a.py (exit 1)"],
    }))
    return tmp_path


def test_deleted_failure_does_not_answer_from_record(zt, repo):
    assert zt.record_hit(repo, "one pk/A", "salt", None, "test command")[0] is None


def test_existing_failure_answers_from_record(zt, repo):
    (repo / "pk/A/test_a.py").write_text("test")
    assert zt.record_hit(repo, "one pk/A", "salt", None, "test command")[0] == {
        "key": "one pk/A", "result": "FAIL", "time": "2026-11-06T10:00:00+00:00",
        "salt": "salt", "command": "test command", "hash": "h", "tail": ["FAIL pk/A/test_a.py (exit 1)"],
    }
