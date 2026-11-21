"""Record-reader contracts for empty test runs."""
import json
import sys

import pytest

from zone_tool.record_hit import record_hit
from zone_tool.record_path import record_path


@pytest.fixture
def record(patch_zt, tmp_path):
    patch_zt("top", lambda: tmp_path)
    patch_zt("snapshot", lambda root: "snapshot")
    patch_zt("code_hash", lambda *args: "hash")
    rec = {"key": "k", "result": "NO TESTS", "exit": 0, "hash": "hash",
           "time": "2026-11-14T12:00:00-06:00", "salt": ""}
    record_path(tmp_path, "k").write_text(json.dumps(rec))
    return rec


def test_covered_accepts_no_tests_record(zt, record, capsys):
    assert zt.cmd_covered([]) == 0
    output = capsys.readouterr().out
    assert "k (NO TESTS)" in output
    assert "PASS" not in output


def test_covered_reports_each_result_in_sorted_record_path_order(zt, patch_zt, tmp_path, capsys):
    patch_zt("top", lambda: tmp_path)
    patch_zt("code_hash", lambda *args: "hash")
    (tmp_path / ".test-record-b.json").write_text(json.dumps({"key": "b", "result": "NO TESTS", "hash": "hash"}))
    (tmp_path / ".test-record-a.json").write_text(json.dumps({"key": "a", "result": "PASS", "hash": "hash"}))
    assert zt.cmd_covered([]) == 0
    output = capsys.readouterr().out
    assert "a (PASS)" in output
    assert "b (NO TESTS)" in output
    assert output.index("a (PASS)") < output.index("b (NO TESTS)")


def test_status_prints_no_tests_and_succeeds(zt, record, capsys):
    assert zt.cmd_test_status([]) == 0
    assert "NO TESTS" in capsys.readouterr().out


def test_commit_record_does_not_treat_no_tests_as_failure(zt, patch_zt, tmp_path, capsys):
    patch_zt("top", lambda: tmp_path)
    patch_zt("git", lambda *args, **kwargs: "commit1")
    rec = {"result": "NO TESTS", "time": "2026-11-14T12:00:00-06:00", "key": "k", "record": "record.json"}
    patch_zt("latest_commit_records", lambda *args: [(0, rec)])
    assert zt.cmd_commit_record(["HEAD"]) == 0
    assert capsys.readouterr().out.startswith("NO TESTS ")


def test_no_tests_record_does_not_answer_cache(record, tmp_path):
    hit, *_ = record_hit(tmp_path, "k", "", None)
    assert hit is None


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
