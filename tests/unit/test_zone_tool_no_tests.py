"""Contracts for empty test runs and their record readers."""
import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ZERO = "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 85 filtered out; finished in 0.00s"


@pytest.fixture(scope="module")
def zt():
    loader = importlib.machinery.SourceFileLoader("zone_tool_no_tests", str(ROOT / "bin" / "zone-tool"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.mark.parametrize("lines, expected", [
    (["test-one: crates/oplog: no tests"], True),
    ([ZERO, ZERO], True),
    ([ZERO, "test result: ok. 3 passed; 0 failed; ..."], False),
    (["===== no tests ran in 0.01s ====="], True),
    (["ok   tests/a.sh"], False),
    ([], False),
    (["test result: FAILED. 0 passed; 1 failed"], False),
], ids=["test-one", "cargo-zero", "cargo-mixed", "pytest-empty", "shell", "empty-output", "cargo-failed"])
def test_no_tests_detection(zt, lines, expected):
    assert zt._ran_no_tests(lines) is expected


@pytest.mark.parametrize("lines, expected", [
    (["===== no tests ran in 0.01s =====",
      "test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.10s"], False),
    (["test-one: x: no tests", "===== 2 passed in 0.02s ====="], False),
    (["Executed 4 tests, with 0 failures (0 unexpected) in 0.1 seconds",
      "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out; finished in 0.00s"], False),
    (["test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s",
      "===== no tests ran in 0.01s ====="], True),
    (["===== no tests ran in 0.01s =====", "===== 1 failed in 0.02s ====="], False),
    (["test-one: x: no tests", "test-one: 0 passed, 0 failed"], False),
    (["===== 2 passed in 0.02s ====="], False),
], ids=["pytest-empty-cargo-ran", "test-one-empty-pytest-ran", "executed-cargo-empty",
        "cargo-empty-pytest-empty", "pytest-empty-pytest-failed", "test-one-empty-summary", "ran-without-empty"])
def test_no_tests_mixed_legs(zt, lines, expected):
    assert zt._ran_no_tests(lines) is expected


def test_evidence_missing_test_id_is_no_tests(zt):
    assert zt._ran_no_tests([
        "test-one: kinds by name (CODETEAM_KINDS_BY_NAME=1): this unit run runs only tests named unit; an unnamed test is a ZUT, unit run only",
        "test-one: tests/runtime/test_plan_check.py::test_jj_that_cannot_start_in_a_gone_tree_exits_2_without_filing: no tests",
    ]) is True


def test_skipped_log_with_no_tests_marker_is_no_tests(zt):
    assert zt._ran_no_tests(["89 skipped in 1.20s", "test-one: pkg: no tests"]) is True


@pytest.mark.parametrize("lines, expected", [
    (["89 skipped in 1.20s"], True),
    (["===== 3 skipped, 2 deselected in 0.10s ====="], True),
    (["1 xfailed, 1 skipped in 0.10s"], False),
    (["2 passed, 1 skipped in 0.10s"], False),
    (["89 skipped in 1.20s", "test result: ok. 3 passed; 0 failed; ..."], False),
], ids=["skipped", "padded-deselected", "xfailed", "passed", "skipped-then-cargo-passed"])
def test_raw_pytest_skipped_detection(zt, lines, expected):
    assert zt._ran_no_tests(lines) is expected


def test_mixed_passed_and_skipped_log_is_not_no_tests(zt):
    assert zt._ran_no_tests([
        "2 passed, 1 skipped in 0.10s", "ok   pkg", "test-one: 1 passed, 0 failed",
    ]) is False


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
