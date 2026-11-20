"""Record-reader contracts for empty test runs."""
import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))


@pytest.fixture(scope="module")
def zt():
    loader = importlib.machinery.SourceFileLoader("zone_tool_no_tests", str(ROOT / "bin" / "zone-tool"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def record(zt, tmp_path, monkeypatch):
    monkeypatch.setattr(zt, "top", lambda: tmp_path)
    monkeypatch.setattr(zt, "snapshot", lambda root: "snapshot")
    monkeypatch.setattr(zt, "code_hash", lambda *args: "hash")
    rec = {"key": "k", "result": "NO TESTS", "exit": 0, "hash": "hash",
           "time": "2026-11-14T12:00:00-06:00", "salt": ""}
    zt.record_path(tmp_path, "k").write_text(json.dumps(rec))
    return rec


def test_covered_accepts_no_tests_record(zt, record, capsys):
    assert zt.cmd_covered([]) == 0
    output = capsys.readouterr().out
    assert output == "covered: on this exact code: k (NO TESTS)\n"
    assert "PASS" not in output


def test_covered_reports_each_result_in_sorted_record_path_order(zt, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(zt, "top", lambda: tmp_path)
    monkeypatch.setattr(zt, "code_hash", lambda *args: "hash")
    (tmp_path / ".test-record-b.json").write_text(json.dumps({"key": "b", "result": "NO TESTS", "hash": "hash"}))
    (tmp_path / ".test-record-a.json").write_text(json.dumps({"key": "a", "result": "PASS", "hash": "hash"}))
    assert zt.cmd_covered([]) == 0
    assert capsys.readouterr().out == "covered: on this exact code: a (PASS); b (NO TESTS)\n"


def test_status_prints_no_tests_and_succeeds(zt, record, capsys):
    assert zt.cmd_test_status([]) == 0
    assert "NO TESTS" in capsys.readouterr().out


def test_commit_record_does_not_treat_no_tests_as_failure(zt, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(zt, "top", lambda: tmp_path)
    monkeypatch.setattr(zt, "git", lambda *args, **kwargs: "commit1")
    rec = {"result": "NO TESTS", "time": "2026-11-14T12:00:00-06:00", "key": "k", "record": "record.json"}
    monkeypatch.setattr(zt, "latest_commit_records", lambda *args: [(0, rec)])
    assert zt.cmd_commit_record(["HEAD"]) == 0
    assert capsys.readouterr().out.startswith("NO TESTS ")


def test_no_tests_record_does_not_answer_cache(zt, record, tmp_path):
    hit, *_ = zt.record_hit(tmp_path, "k", "", None)
    assert hit is None


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
