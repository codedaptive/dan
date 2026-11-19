import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def module(load_session_module):
    return load_session_module("codegraph_run", SimpleNamespace(
        subprocess=SimpleNamespace(run=Mock(), TimeoutExpired=subprocess.TimeoutExpired)
    ))


def test_run_passes_argv_and_returns_process_result(module):
    argv = ["codegraph", "affected", "file.py"]
    module.host.subprocess.run.return_value = SimpleNamespace(
        returncode=1, stdout="out", stderr="err"
    )

    assert module.codegraph_run(argv) == (1, "out", "err")
    assert module.host.subprocess.run.call_args.args == (argv,)


def test_run_uses_capture_text_and_timeout_options(module):
    module.host.subprocess.run.return_value = SimpleNamespace(
        returncode=0, stdout="", stderr=""
    )

    module.codegraph_run(["codegraph"])

    assert module.host.subprocess.run.call_args.kwargs == {
        "capture_output": True,
        "text": True,
        "timeout": 600,
    }


@pytest.mark.parametrize(("argv", "expected"), [
    (["codegraph", "checkpoint", "--json", "/work/tree"], "codegraph not found on PATH"),
    (["git", "-C", "/work/tree", "rev-parse", "--is-inside-work-tree"], "git not found on PATH"),
])
def test_missing_executable_returns_127(module, argv, expected):
    module.host.subprocess.run.side_effect = FileNotFoundError()

    assert module.codegraph_run(argv) == (127, "", expected)


def test_missing_absolute_executable_returns_127_without_path_suffix(module):
    module.host.subprocess.run.side_effect = FileNotFoundError()

    assert module.codegraph_run(["/tool/bin/codeteam-seed-index"]) == (
        127, "", "/tool/bin/codeteam-seed-index not found"
    )


def test_missing_relative_executable_with_slash_returns_127_without_path_suffix(module):
    module.host.subprocess.run.side_effect = FileNotFoundError()

    assert module.codegraph_run(["bin/x"]) == (127, "", "bin/x not found")


@pytest.mark.parametrize(("executable", "expected"), [
    ("/tool/bin/codeteam-seed-index", "/tool/bin/codeteam-seed-index is not executable"),
    ("codegraph", "codegraph is not executable"),
])
def test_non_executable_returns_126(module, executable, expected):
    module.host.subprocess.run.side_effect = PermissionError()

    assert module.codegraph_run([executable]) == (126, "", expected)


def test_other_start_error_returns_126_with_strerror(module):
    module.host.subprocess.run.side_effect = OSError(8, "Exec format error")

    assert module.codegraph_run(["/tool/bin/codeteam-seed-index", "/w"]) == (
        126, "", "/tool/bin/codeteam-seed-index could not be run: Exec format error"
    )


def test_other_start_error_without_strerror_returns_126_with_error_text(module):
    module.host.subprocess.run.side_effect = OSError("boom")

    result = module.codegraph_run(["/tool/bin/codeteam-seed-index", "/w"])

    assert result == (126, "", "/tool/bin/codeteam-seed-index could not be run: boom")
    assert "None" not in result[2]


def test_timeout_returns_124(module):
    module.host.subprocess.run.side_effect = subprocess.TimeoutExpired("codegraph", 600)

    assert module.codegraph_run(["codegraph"]) == (
        124, "", "codegraph timed out after 600 s"
    )
