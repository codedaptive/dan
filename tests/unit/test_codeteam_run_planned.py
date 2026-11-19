"""share/codeteam_run_planned.py alone (D526): each planned test runs by its kind from the repo root with the
children's environment, one ok or FAIL line each and the totals; pytest's exit 5, or exit 0 with a summary counting
only skipped tests, counts as neither. subprocess is a fake; nothing runs. cmd_test_one with it: the zone-tool test-one tests (tests/unit/test_zone_tool_*.py,
zone/tests/integration/zone-tool-kinds.py, zone/tests/integration/zone-tool-rit-selector.py).
"""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))  # run_planned imports lane_leg_ran from share/
spec = importlib.util.spec_from_file_location("codeteam_run_planned", ROOT / "share" / "codeteam_run_planned.py")
module = importlib.util.module_from_spec(spec)
dont_write_bytecode = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
finally:
    sys.dont_write_bytecode = dont_write_bytecode

PYTEST = ["py3", "-m", "pytest", "-q"]
ENV = {"HOME": "/h"}


@pytest.fixture
def runs(monkeypatch):
    """codes: path -> exit code (default 0); calls: (cmd, cwd, env) per run."""
    f = SimpleNamespace(codes={}, calls=[], lines={})

    def run(cmd, cwd, env):
        f.calls.append((cmd, cwd, env))
        return SimpleNamespace(returncode=f.codes.get(cmd[-1], 0))

    class Popen:
        def __init__(self, cmd, cwd, env, **kwargs):
            f.calls.append((cmd, cwd, env))
            self.stdout = iter(f.lines.get(cmd[-1], []))
            self.code = f.codes.get(cmd[-1], 0)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def wait(self):
            return self.code

    monkeypatch.setattr(module, "subprocess", SimpleNamespace(run=run, Popen=Popen, PIPE=-1, STDOUT=-2))
    return f


def test_each_kind_runs_its_own_command_from_the_root_with_the_env(runs, capsys):
    planned = [("py", "pkg"), ("script", "tests/unit/a.py"), ("sh", "tests/b.sh")]
    assert module.run_planned(planned, PYTEST, "py3", Path("/repo"), ENV, "pkg") == 0
    assert runs.calls == [(["py3", "-m", "pytest", "-q", "pkg"], Path("/repo"), ENV),
                          (["py3", "tests/unit/a.py"], Path("/repo"), ENV),
                          (["bash", "tests/b.sh"], Path("/repo"), ENV)]
    assert capsys.readouterr().out.splitlines() == [
        "test-one: run py3 -m pytest -q pkg", "ok   pkg",
        "test-one: run py3 tests/unit/a.py", "ok   tests/unit/a.py",
        "test-one: run bash tests/b.sh", "ok   tests/b.sh",
        "test-one: 3 passed, 0 failed"]


def test_a_failure_is_named_and_exits_1(runs, capsys):
    runs.codes = {"tests/b.sh": 3}
    assert module.run_planned([("sh", "tests/a.sh"), ("sh", "tests/b.sh")], PYTEST, "py3", Path("/r"), ENV, "t") == 1
    out = capsys.readouterr().out.splitlines()
    assert "FAIL tests/b.sh (exit 3)" in out
    assert out[-1] == "test-one: 1 passed, 1 failed: tests/b.sh"


def test_pytest_collecting_nothing_is_neither_pass_nor_fail(runs, capsys):
    runs.codes = {"empty": 5, "full": 0}
    assert module.run_planned([("py", "empty"), ("py", "full")], PYTEST, "py3", Path("/r"), ENV, "t") == 0
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: 1 passed, 0 failed"


def test_exit_5_from_a_script_is_a_failure(runs, capsys):
    runs.codes = {"s.sh": 5}
    assert module.run_planned([("sh", "s.sh")], PYTEST, "py3", Path("/r"), ENV, "t") == 1
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: 0 passed, 1 failed: s.sh"


@pytest.mark.parametrize("planned", [[], [("py", "empty")]])
def test_nothing_run_says_no_tests_and_exits_0(runs, capsys, planned):
    runs.codes = {"empty": 5}
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: pkg: no tests"


def test_skipped_only_pytest_is_no_tests(runs, capsys):
    runs.lines = {"pkg": ["89 skipped in 1.20s\n"]}
    assert module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: pkg: no tests"


def test_skipped_with_deselection_and_warning_is_no_tests(runs, capsys):
    runs.lines = {"pkg": ["===== 3 skipped, 2 deselected, 1 warning in 0.10s =====\n"]}
    assert module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: pkg: no tests"


def test_passed_and_skipped_pytest_counts_as_passed(runs, capsys):
    runs.lines = {"pkg": ["2 passed, 1 skipped in 0.10s\n"]}
    assert module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    out = capsys.readouterr().out.splitlines()
    assert "ok   pkg" in out
    assert out[-1] == "test-one: 1 passed, 0 failed"


def test_skipped_pytest_and_passing_shell_count_only_shell(runs, capsys):
    runs.lines = {"pkg": ["89 skipped in 1.20s\n"]}
    assert module.run_planned([("py", "pkg"), ("sh", "test.sh")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    out = capsys.readouterr().out.splitlines()
    assert "ok   test.sh" in out
    assert out[-1] == "test-one: 1 passed, 0 failed"


def test_pytest_output_is_echoed_in_order_before_ok(runs, capsys):
    runs.lines = {"pkg": ["first line\n", "second line\n", "1 passed in 0.10s\n"]}
    assert module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    assert capsys.readouterr().out.splitlines() == [
        "test-one: run py3 -m pytest -q pkg", "first line", "second line", "1 passed in 0.10s",
        "ok   pkg", "test-one: 1 passed, 0 failed"]


@pytest.mark.parametrize("count", ["1 failed", "1 xfailed", "1 xpassed"])
def test_skipped_with_other_outcomes_counts_as_a_run(runs, capsys, count):
    runs.lines = {"pkg": [f"===== {count}, 1 skipped in 0.10s =====\n"]}
    assert module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: 1 passed, 0 failed"


def test_pytest_failure_remains_failure_even_with_skipped_summary(runs, capsys):
    runs.codes = {"pkg": 1}
    runs.lines = {"pkg": ["89 skipped in 1.20s\n"]}
    assert module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 1
    out = capsys.readouterr().out.splitlines()
    assert "FAIL pkg (exit 1)" in out
    assert out[-1] == "test-one: 0 passed, 1 failed: pkg"


def test_skipped_pytest_with_atexit_output_is_no_tests(runs, capsys):
    runs.lines = {"pkg": ["89 skipped in 1.20s\n", "bye from atexit\n"]}
    assert module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: pkg: no tests"


def test_pytest_output_error_kills_before_exit_and_propagates(runs, monkeypatch):
    events = []

    def output():
        yield "pytest started\n"
        raise OSError("output failed")

    class Popen:
        def __init__(self, *args, **kwargs):
            self.stdout = output()

        def __enter__(self):
            return self

        def kill(self):
            events.append("kill")

        def __exit__(self, *args):
            events.append("exit")

    monkeypatch.setattr(module.subprocess, "Popen", Popen)
    with pytest.raises(OSError, match="output failed"):
        module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg")
    assert events == ["kill", "exit"]


def test_pytest_interrupt_kills_before_exit_and_propagates(runs, monkeypatch, capsys):
    events = []

    def output():
        yield "pytest started\n"
        raise KeyboardInterrupt

    class Popen:
        def __init__(self, *args, **kwargs):
            self.stdout = output()

        def __enter__(self):
            return self

        def kill(self):
            events.append("kill")

        def __exit__(self, *args):
            events.append("exit")

    monkeypatch.setattr(module.subprocess, "Popen", Popen)
    with pytest.raises(KeyboardInterrupt):
        module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg")
    assert events == ["kill", "exit"]
    assert capsys.readouterr().out.splitlines() == ["test-one: run py3 -m pytest -q pkg", "pytest started"]
