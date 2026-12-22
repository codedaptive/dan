# codechi:test zit
import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.runtime.planning import codegraph_run
from types import SimpleNamespace


@pytest.fixture
def proc():
    return FakeProc(FakeClock())


def test_run_passes_argv_and_returns_process_result(proc):
    argv = ["codegraph", "affected", "file.py"]
    proc.programs["codegraph"] = lambda request: (0, Result(1, b"out", b"err"))
    assert codegraph_run(SimpleNamespace(proc=proc), argv) == (1, "out", "err")
    assert list(next(iter(proc.processes.values())).invocation.argv) == argv


def test_run_uses_capture_and_text_options(proc):
    proc.programs["codegraph"] = lambda request: (0, Result(0, "café\r\n".encode(), b"diagnostic"))
    assert codegraph_run(SimpleNamespace(proc=proc), ["codegraph"]) == (0, "café\n", "diagnostic")


def fail(error):
    def start(request):
        raise error
    return start


@pytest.mark.parametrize(("argv", "expected"), [
    (["codegraph", "checkpoint", "--json", "/work/tree"], "codegraph not found on PATH"),
    (["git", "-C", "/work/tree", "rev-parse", "--is-inside-work-tree"], "git not found on PATH"),
])
def test_missing_executable_returns_127(proc, argv, expected):

    assert codegraph_run(SimpleNamespace(proc=proc), argv) == (127, "", expected)


def test_missing_absolute_executable_returns_127_without_path_suffix(proc):

    assert codegraph_run(SimpleNamespace(proc=proc), ["/tool/bin/codegraph"]) == (
        127, "", "/tool/bin/codegraph not found"
    )


def test_missing_relative_executable_with_slash_returns_127_without_path_suffix(proc):

    assert codegraph_run(SimpleNamespace(proc=proc), ["bin/x"]) == (127, "", "bin/x not found")


@pytest.mark.parametrize(("executable", "expected"), [
    ("/tool/bin/codegraph", "/tool/bin/codegraph is not executable"),
    ("codegraph", "codegraph is not executable"),
])
def test_non_executable_returns_126(proc, executable, expected):
    proc.programs[executable] = fail(PermissionError())

    assert codegraph_run(SimpleNamespace(proc=proc), [executable]) == (126, "", expected)


def test_other_start_error_returns_126_with_strerror(proc):
    proc.programs["/tool/bin/codegraph"] = fail(OSError(8, "Exec format error"))

    assert codegraph_run(SimpleNamespace(proc=proc), ["/tool/bin/codegraph", "/w"]) == (
        126, "", "/tool/bin/codegraph could not be run: Exec format error"
    )


def test_other_start_error_without_strerror_returns_126_with_error_text(proc):
    proc.programs["/tool/bin/codegraph"] = fail(OSError("boom"))

    result = codegraph_run(SimpleNamespace(proc=proc), ["/tool/bin/codegraph", "/w"])

    assert result == (126, "", "/tool/bin/codegraph could not be run: boom")
    assert "None" not in result[2]
