"""Test planned runs with fake processes and clock.

Python test files share a pytest leg per folder (a repeated basename runs alone), folders and other kinds have their
own legs;
results include leg wall seconds, and pytest legs with no tests count as neither pass nor failure.
"""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))  # run_planned imports lane_leg_ran, lane_strip_colour from share/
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
    """codes: path -> exit code (default 0); calls: (cmd, cwd, env) per run. The fake models a run's exit status as 5
    only when every file it runs has code 5 (pytest's rule), else the highest other code, else 0."""
    f = SimpleNamespace(codes={}, calls=[], lines={})

    def code(cmd):
        is_pytest = cmd[:len(PYTEST)] == PYTEST
        paths = [arg for arg in cmd[len(PYTEST):] if not arg.startswith("-")] if is_pytest else cmd[-1:]
        codes = [f.codes.get(path, 0) for path in paths]
        if codes and all(value == 5 for value in codes):
            return 5
        return max((value for value in codes if value != 5), default=0)

    def run(cmd, cwd, env):
        f.calls.append((cmd, cwd, env))
        return SimpleNamespace(returncode=code(cmd))

    class Popen:
        def __init__(self, cmd, cwd, env, **kwargs):
            f.calls.append((cmd, cwd, env))
            self.stdout = iter(line for path in cmd for line in f.lines.get(path, []))
            self.code = code(cmd)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def wait(self):
            return self.code

    monkeypatch.setattr(module, "subprocess", SimpleNamespace(run=run, Popen=Popen, PIPE=-1, STDOUT=-2))
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: 0.0), raising=False)
    return f


def test_each_kind_runs_its_own_command_from_the_root_with_the_env(runs, capsys):
    planned = [("py", "pkg"), ("script", "tests/unit/a.py"), ("sh", "tests/b.sh")]
    assert module.run_planned(planned, PYTEST, "py3", Path("/repo"), ENV, "pkg") == 0
    assert runs.calls == [(["py3", "-m", "pytest", "-q", "pkg"], Path("/repo"), ENV),
                          (["py3", "tests/unit/a.py"], Path("/repo"), ENV),
                          (["bash", "tests/b.sh"], Path("/repo"), ENV)]
    assert capsys.readouterr().out.splitlines() == [
        "test-one: run py3 -m pytest -q pkg", "ok   pkg (0.0 s)",
        "test-one: run py3 tests/unit/a.py", "ok   tests/unit/a.py (0.0 s)",
        "test-one: run bash tests/b.sh", "ok   tests/b.sh (0.0 s)",
        "test-one: 3 passed, 0 failed"]


def test_a_failure_is_named_and_exits_1(runs, capsys):
    runs.codes = {"tests/b.sh": 3}
    assert module.run_planned([("sh", "tests/a.sh"), ("sh", "tests/b.sh")], PYTEST, "py3", Path("/r"), ENV, "t") == 1
    out = capsys.readouterr().out.splitlines()
    assert "FAIL tests/b.sh (exit 3, 0.0 s)" in out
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
    assert "ok   pkg (0.0 s)" in out
    assert out[-1] == "test-one: 1 passed, 0 failed"


def test_skipped_pytest_and_passing_shell_count_only_shell(runs, capsys):
    runs.lines = {"pkg": ["89 skipped in 1.20s\n"]}
    assert module.run_planned([("py", "pkg"), ("sh", "test.sh")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    out = capsys.readouterr().out.splitlines()
    assert "ok   test.sh (0.0 s)" in out
    assert out[-1] == "test-one: 1 passed, 0 failed"


def test_pytest_output_is_echoed_in_order_before_ok(runs, capsys):
    runs.lines = {"pkg": ["first line\n", "second line\n", "1 passed in 0.10s\n"]}
    assert module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg") == 0
    assert capsys.readouterr().out.splitlines() == [
        "test-one: run py3 -m pytest -q pkg", "first line", "second line", "1 passed in 0.10s",
        "ok   pkg (0.0 s)", "test-one: 1 passed, 0 failed"]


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
    assert "FAIL pkg (exit 1, 0.0 s)" in out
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


def test_batch_files_at_first_position_preserving_other_legs(runs, capsys):
    planned = [("sh", "before.sh"), ("py", "tests/unit/test_a.py"), ("py", "pkg"),
               ("script", "check.py"), ("py", "tests/unit/test_b.py"), ("sh", "after.sh")]
    assert module.run_planned(planned, PYTEST, "py3", Path("/repo"), ENV, "t") == 0
    assert runs.calls == [
        (["bash", "before.sh"], Path("/repo"), ENV),
        (["py3", "-m", "pytest", "-q", "--continue-on-collection-errors",
          "tests/unit/test_a.py", "tests/unit/test_b.py"], Path("/repo"), ENV),
        (["py3", "-m", "pytest", "-q", "pkg"], Path("/repo"), ENV),
        (["py3", "check.py"], Path("/repo"), ENV),
        (["bash", "after.sh"], Path("/repo"), ENV),
    ]
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: 5 passed, 0 failed"


def test_files_in_distinct_folders_run_in_separate_legs_at_first_position(runs, capsys):
    planned = [("py", "tests/unit/test_x.py"), ("py", "zone/tests/integration/test_x.py"),
               ("py", "tests/unit/test_y.py")]
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 0
    assert runs.calls == [
        (["py3", "-m", "pytest", "-q", "--continue-on-collection-errors",
          "tests/unit/test_x.py", "tests/unit/test_y.py"], Path("/r"), ENV),
        (["py3", "-m", "pytest", "-q", "zone/tests/integration/test_x.py"], Path("/r"), ENV),
    ]
    out = capsys.readouterr().out.splitlines()
    assert "ok   2 pytest files (0.0 s)" in out
    assert "ok   zone/tests/integration/test_x.py (0.0 s)" in out
    assert out[-1] == "test-one: 2 passed, 0 failed"


def test_first_file_failure_names_file_in_leg_and_summary(runs, capsys):
    planned = [("py", "tests/unit/test_a.py"), ("py", "tests/unit/test_b.py"),
               ("py", "tests/unit/test_c.py")]
    runs.codes = {"tests/unit/test_a.py": 1}
    runs.lines = {"tests/unit/test_a.py": ["FAILED tests/unit/test_a.py::t - assert\n"]}
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 1
    out = capsys.readouterr().out.splitlines()
    assert "FAIL tests/unit/test_a.py (exit 1, 0.0 s)" in out
    assert out[-1] == "test-one: 0 passed, 1 failed: tests/unit/test_a.py"


def test_duplicate_normalized_basename_runs_alone_at_its_position(runs, capsys):
    planned = [("py", "tests/unit/test_a.py"), ("sh", "between.sh"),
               ("py", "tests/unit/./test_a.py")]
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 0
    assert runs.calls == [
        (["py3", "-m", "pytest", "-q", "tests/unit/test_a.py"], Path("/r"), ENV),
        (["bash", "between.sh"], Path("/r"), ENV),
        (["py3", "-m", "pytest", "-q", "tests/unit/./test_a.py"], Path("/r"), ENV),
    ]
    out = capsys.readouterr().out.splitlines()
    assert "ok   tests/unit/test_a.py (0.0 s)" in out
    assert "ok   tests/unit/./test_a.py (0.0 s)" in out
    assert out[-1] == "test-one: 3 passed, 0 failed"


def test_later_unique_file_joins_batch_before_duplicate(runs):
    planned = [("py", "tests/unit/test_a.py"), ("sh", "tests/s.sh"),
               ("py", "tests/unit/./test_a.py"), ("py", "tests/unit/test_b.py")]
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 0
    assert [cmd for cmd, _, _ in runs.calls] == [
        [*PYTEST, "--continue-on-collection-errors", "tests/unit/test_a.py", "tests/unit/test_b.py"],
        ["bash", "tests/s.sh"],
        [*PYTEST, "tests/unit/./test_a.py"],
    ]


def test_single_file_uses_original_command_and_file_label(runs, capsys):
    assert module.run_planned([("py", "tests/unit/test_a.py")], PYTEST, "py3", Path("/r"), ENV, "t") == 0
    assert runs.calls == [(["py3", "-m", "pytest", "-q", "tests/unit/test_a.py"], Path("/r"), ENV)]
    assert capsys.readouterr().out.splitlines() == [
        "test-one: run py3 -m pytest -q tests/unit/test_a.py",
        "ok   tests/unit/test_a.py (0.0 s)", "test-one: 1 passed, 0 failed"]


def test_passing_batch_uses_file_count_label(runs, capsys):
    planned = [("py", "tests/unit/test_a.py"), ("py", "tests/unit/test_b.py")]
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 0
    out = capsys.readouterr().out.splitlines()
    assert "ok   2 pytest files (0.0 s)" in out
    assert out[-1] == "test-one: 1 passed, 0 failed"


def test_batch_with_empty_file_and_passing_file_is_ok(runs, capsys):
    planned = [("py", "tests/unit/test_a.py"), ("py", "tests/unit/test_b.py")]
    runs.codes = {"tests/unit/test_a.py": 5}
    runs.lines = {"tests/unit/test_b.py": ["1 passed in 0.1s\n"]}
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 0
    out = capsys.readouterr().out.splitlines()
    assert "ok   2 pytest files (0.0 s)" in out
    assert out[-1] == "test-one: 1 passed, 0 failed"


def test_coloured_batch_failure_names_file_in_leg_and_summary(runs, capsys):
    planned = [("py", "tests/unit/test_a.py"), ("py", "tests/unit/test_b.py")]
    runs.codes = {"tests/unit/test_b.py": 1}
    runs.lines = {"tests/unit/test_b.py": ["\x1b[31mFAILED\x1b[0m tests/unit/test_b.py::t - assert 0\n"]}
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 1
    out = capsys.readouterr().out.splitlines()
    assert "FAIL tests/unit/test_b.py (exit 1, 0.0 s)" in out
    assert out[-1] == "test-one: 0 passed, 1 failed: tests/unit/test_b.py"


def test_failed_batch_names_output_paths_once_in_first_seen_order(runs, capsys):
    planned = [("py", "tests/unit/test_a.py"), ("py", "tests/unit/test_b.py"),
               ("py", "tests/unit/test_c.py")]
    runs.codes = {"tests/unit/test_c.py": 1}
    runs.lines = {"tests/unit/test_c.py": [
        "FAILED tests/unit/test_b.py::test_x - assert\n",
        "ERROR tests/unit/test_c.py\n",
        "FAILED tests/unit/test_b.py::test_y - assert\n",
    ]}
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 1
    out = capsys.readouterr().out.splitlines()
    assert "FAIL tests/unit/test_b.py tests/unit/test_c.py (exit 1, 0.0 s)" in out
    assert out[-1] == "test-one: 0 passed, 1 failed: tests/unit/test_b.py tests/unit/test_c.py"


def test_failed_batch_without_named_paths_uses_file_count_label(runs, capsys):
    planned = [("py", "tests/unit/test_a.py"), ("py", "tests/unit/test_b.py")]
    runs.codes = {"tests/unit/test_b.py": 2}
    runs.lines = {"tests/unit/test_b.py": ["collection interrupted\n"]}
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 1
    out = capsys.readouterr().out.splitlines()
    assert "FAIL 2 pytest files (exit 2, 0.0 s)" in out
    assert out[-1] == "test-one: 0 passed, 1 failed: 2 pytest files"


def test_leg_seconds_on_success_and_failure(runs, monkeypatch, capsys):
    times = iter([10.0, 11.24, 20.0, 22.36])
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: next(times)), raising=False)
    runs.codes = {"tests/b.sh": 3}
    assert module.run_planned([("sh", "tests/a.sh"), ("sh", "tests/b.sh")],
                              PYTEST, "py3", Path("/r"), ENV, "t") == 1
    out = capsys.readouterr().out.splitlines()
    assert "ok   tests/a.sh (1.2 s)" in out
    assert "FAIL tests/b.sh (exit 3, 2.4 s)" in out
    assert out[-1] == "test-one: 1 passed, 1 failed: tests/b.sh"


def test_skipped_only_batch_is_no_tests(runs, capsys):
    planned = [("py", "tests/unit/test_a.py"), ("py", "tests/unit/test_b.py")]
    runs.lines = {"tests/unit/test_b.py": ["2 skipped in 0.10s\n"]}
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 0
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: t: no tests"


def test_batch_exit_five_is_no_tests(runs, capsys):
    planned = [("py", "tests/unit/test_a.py"), ("py", "tests/unit/test_b.py")]
    runs.codes = {"tests/unit/test_a.py": 5, "tests/unit/test_b.py": 5}
    assert module.run_planned(planned, PYTEST, "py3", Path("/r"), ENV, "t") == 0
    assert capsys.readouterr().out.splitlines()[-1] == "test-one: t: no tests"
