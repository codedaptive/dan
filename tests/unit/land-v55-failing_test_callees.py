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
def run_callees(monkeypatch, tmp_path):
    (tmp_path / ".codegraph").mkdir()
    monkeypatch.setattr(cl, "function_ranges", Mock(return_value=[("test_it", 10, 30)]), raising=False)
    run = Mock()
    monkeypatch.setattr(cl.subprocess, "run", run)
    return run


def answer(run, definitions, returncode=0):
    run.return_value = SimpleNamespace(returncode=returncode, stdout=json.dumps({"definitions": definitions}))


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


def test_folder_index_takes_precedence_over_repo(run_callees, tmp_path):
    repo = tmp_path / "repo"
    (repo / ".codegraph").mkdir(parents=True)
    team = SimpleNamespace(repo=repo)
    answer(run_callees, [{"callees": [], "total": 0, "truncated": False}])
    assert cl.failing_test_callees(team, tmp_path, "tests/test.py", 17) == []
    assert run_callees.call_args.args[0][-2:] == ["-p", str(tmp_path)]
    cl.function_ranges.assert_called_once_with(team, tmp_path, "tests/test.py", 17)


def test_repo_index_is_cli_root_when_folder_has_none(run_callees, tmp_path):
    (tmp_path / ".codegraph").rmdir()
    repo = tmp_path / "repo"
    (repo / ".codegraph").mkdir(parents=True)
    team = SimpleNamespace(repo=repo)
    answer(run_callees, [{"callees": [], "total": 0, "truncated": False}])
    assert cl.failing_test_callees(team, tmp_path, "tests/test.py", 17) == []
    assert run_callees.call_args.args[0][-2:] == ["-p", str(repo)]
    cl.function_ranges.assert_called_once_with(team, tmp_path, "tests/test.py", 17)


def test_neither_index_skips_cli_when_ranges_unavailable(run_callees, tmp_path):
    (tmp_path / ".codegraph").rmdir()
    team = SimpleNamespace(repo=tmp_path / "repo")
    cl.function_ranges.return_value = None
    assert cl.failing_test_callees(team, tmp_path, "tests/test.py", 17) is None
    run_callees.assert_not_called()


def test_broken_folder_index_symlink_is_cli_root(run_callees, tmp_path):
    (tmp_path / ".codegraph").rmdir()
    (tmp_path / ".codegraph").symlink_to(tmp_path / "missing")
    repo = tmp_path / "repo"
    (repo / ".codegraph").mkdir(parents=True)
    answer(run_callees, [{"callees": [], "total": 0, "truncated": False}])
    assert cl.failing_test_callees(SimpleNamespace(repo=repo), tmp_path, "tests/test.py", 17) == []
    assert run_callees.call_args.args[0][-2:] == ["-p", str(tmp_path)]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
