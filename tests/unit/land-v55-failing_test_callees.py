"""Callees of the function enclosing the failing test."""
import importlib.machinery
import importlib.util
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_test_callees", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def tmp_path():
    return Path("/virtual/folder")


@pytest.fixture
def run_callees(monkeypatch, tmp_path):
    monkeypatch.setattr(cl, "index_root", Mock(return_value=tmp_path), raising=False)
    monkeypatch.setattr(cl, "function_ranges", Mock(return_value=[("test_it", 10, 30)]), raising=False)
    run = Mock()
    monkeypatch.setattr(cl.subprocess, "run", run)
    return run


def answer(run, definitions, returncode=0, **overrides):
    callees = [callee for definition in definitions for callee in definition.get("callees", [])]
    payload = {"definitions": definitions, "callees": callees, "total": len(callees),
               "limit": 10000, "truncated": False}
    payload.update(overrides)
    run.return_value = SimpleNamespace(returncode=returncode, stdout=json.dumps(payload))


def test_requests_large_callee_limit_and_passes_point(run_callees, tmp_path):
    answer(run_callees, [{"callees": [], "total": 0, "limit": 20, "truncated": False}])
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) == []
    cl.function_ranges.assert_called_once_with(None, tmp_path, "tests/test.py", 17)
    argv = run_callees.call_args.args[0]
    assert argv[:6] == [cl.CG, "callees", "test_it", "-f", "tests/test.py", "-j"]
    assert int(argv[argv.index("-l") + 1]) >= 10000
    assert argv[-2:] == ["-p", str(tmp_path)]


def test_twenty_first_callee_is_returned_when_complete(run_callees, tmp_path):
    callees = [{"filePath": f"app/{i}.py", "startLine": str(i)} for i in range(1, 22)]
    answer(run_callees, [{"callees": callees, "total": 21, "limit": 10000, "truncated": False}])
    result = cl.failing_test_callees(None, tmp_path, "tests/test.py", 17)
    assert len(result) == 21
    assert result[-1] == ("app/21.py", 21)


def test_fewer_callees_than_total_returns_none(run_callees, tmp_path):
    callees = [{"filePath": f"app/{i}.py", "startLine": i} for i in range(1, 21)]
    answer(run_callees, [{"callees": callees, "total": 21, "limit": 20, "truncated": False}])
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) is None


def test_truncated_definition_returns_none(run_callees, tmp_path):
    answer(run_callees, [{"callees": [], "total": 0, "limit": 20, "truncated": True}])
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) is None


@pytest.mark.parametrize("missing", ["callees", "total", "truncated"])
def test_missing_completeness_field_returns_none(run_callees, tmp_path, missing):
    definition = {"callees": [], "total": 0, "limit": 20, "truncated": False}
    del definition[missing]
    answer(run_callees, [definition])
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) is None


def test_all_definitions_contribute_callees(run_callees, tmp_path):
    answer(run_callees, [
        {"callees": [{"filePath": "app/a.py", "startLine": "12"}], "total": 1, "truncated": False},
        {"callees": [{"filePath": "lib/b.py", "startLine": 30}], "total": 1, "truncated": False},
    ])
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) == [("app/a.py", 12), ("lib/b.py", 30)]


def test_top_level_truncated_returns_none(run_callees, tmp_path):
    answer(run_callees, [
        {"callees": [{"filePath": "app/a.py", "startLine": 12}], "total": 1, "truncated": False},
    ], truncated=True)
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) is None


def test_top_level_fewer_callees_than_total_returns_none(run_callees, tmp_path):
    answer(run_callees, [
        {"callees": [{"filePath": "app/b.py", "startLine": 23}], "total": 1, "truncated": False},
    ], total=2)
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) is None


def test_whole_answer_returns_definition_callees_in_order(run_callees, tmp_path):
    answer(run_callees, [
        {"callees": [{"filePath": "app/first.py", "startLine": "12"},
                     {"filePath": "app/second.py", "startLine": 25}], "total": 2, "truncated": False},
        {"callees": [{"filePath": "lib/third.py", "startLine": "34"}], "total": 1, "truncated": False},
    ])
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) == [
        ("app/first.py", 12), ("app/second.py", 25), ("lib/third.py", 34),
    ]


def test_later_incomplete_definition_invalidates_result(run_callees, tmp_path):
    answer(run_callees, [
        {"callees": [], "total": 0, "truncated": False},
        {"callees": [], "total": 1, "truncated": False},
    ])
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) is None


@pytest.mark.parametrize("ranges", [None, []])
def test_unavailable_or_empty_range_skips_cli(run_callees, tmp_path, ranges):
    cl.function_ranges.return_value = ranges
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) == ranges
    cl.function_ranges.assert_called_once_with(None, tmp_path, "tests/test.py", 17)
    run_callees.assert_not_called()


@pytest.mark.parametrize("output", ["not json", '{"definitions": {}}', '{"definitions": [{"callees": [{"filePath": "a.py"}], "total": 1, "truncated": false}]}'])
def test_bad_json_or_shape_returns_none(run_callees, tmp_path, output):
    run_callees.return_value = SimpleNamespace(returncode=0, stdout=output)
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) is None


def test_nonzero_exit_returns_none(run_callees, tmp_path):
    answer(run_callees, [], returncode=1)
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) is None


@pytest.mark.parametrize("error", [OSError("missing"), subprocess.TimeoutExpired("codegraph", 1)])
def test_command_failure_returns_none(run_callees, tmp_path, error):
    run_callees.side_effect = error
    assert cl.failing_test_callees(None, tmp_path, "tests/test.py", 17) is None


def test_selected_root_is_passed_to_cli(run_callees, tmp_path):
    team = SimpleNamespace(repo=Path("/virtual/repo"))
    cl.index_root.return_value = Path("/virtual/selected")
    answer(run_callees, [{"callees": [], "total": 0, "truncated": False}])
    assert cl.failing_test_callees(team, tmp_path, "tests/test.py", 17) == []
    cl.function_ranges.assert_called_once_with(team, tmp_path, "tests/test.py", 17)
    cl.index_root.assert_called_once_with(team, tmp_path)
    assert run_callees.call_args.args[0][-2:] == ["-p", "/virtual/selected"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
