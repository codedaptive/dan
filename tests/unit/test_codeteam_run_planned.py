"""Planned test runs preserve commands, results, and output."""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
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
A, B, C = "tests/unit/test_a.py", "tests/unit/test_b.py", "tests/unit/test_c.py"
PAIR = [("py", A), ("py", B)]


@pytest.fixture
def runs(monkeypatch):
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


@pytest.mark.parametrize("case", [
    pytest.param(dict(planned=[("py", "pkg"), ("script", "tests/unit/a.py"), ("sh", "tests/b.sh")], cwd="/repo", target="pkg",
                      calls=[(["py3", "-m", "pytest", "-q", "pkg"], Path("/repo"), ENV), (["py3", "tests/unit/a.py"], Path("/repo"), ENV), (["bash", "tests/b.sh"], Path("/repo"), ENV)],
                      full=["test-one: run py3 -m pytest -q pkg", "ok   pkg (0.0 s)", "test-one: run py3 tests/unit/a.py", "ok   tests/unit/a.py (0.0 s)", "test-one: run bash tests/b.sh", "ok   tests/b.sh (0.0 s)", "test-one: 3 passed, 0 failed"]), id="each-kind"),
    pytest.param(dict(planned=[("sh", "tests/a.sh"), ("sh", "tests/b.sh")], codes={"tests/b.sh": 3}, rc=1, contains=["FAIL tests/b.sh (exit 3, 0.0 s)"], last="test-one: 1 passed, 1 failed: tests/b.sh"), id="shell-failure"),
    pytest.param(dict(planned=[("py", "empty"), ("py", "full")], codes={"empty": 5, "full": 0}, last="test-one: 1 passed, 0 failed"), id="empty-and-full"),
    pytest.param(dict(planned=[("sh", "s.sh")], codes={"s.sh": 5}, rc=1, last="test-one: 0 passed, 1 failed: s.sh"), id="shell-exit-five"),
    pytest.param(dict(planned=[], codes={"empty": 5}, target="pkg", last="test-one: pkg: no tests"), id="nothing-planned"),
    pytest.param(dict(planned=[("py", "empty")], codes={"empty": 5}, target="pkg", last="test-one: pkg: no tests"), id="nothing-collected"),
    *[pytest.param(dict(planned=[("py", "pkg")], lines={"pkg": lines}, target="pkg", last=last), id=ident) for ident, lines, last in [
        ("skipped", ["89 skipped in 1.20s\n"], "test-one: pkg: no tests"),
        ("warning", ["===== 3 skipped, 2 deselected, 1 warning in 0.10s =====\n"], "test-one: pkg: no tests"),
        ("atexit", ["89 skipped in 1.20s\n", "bye from atexit\n"], "test-one: pkg: no tests"),
        ("failed", ["===== 1 failed, 1 skipped in 0.10s =====\n"], "test-one: 1 passed, 0 failed"),
        ("xfailed", ["===== 1 xfailed, 1 skipped in 0.10s =====\n"], "test-one: 1 passed, 0 failed"),
        ("xpassed", ["===== 1 xpassed, 1 skipped in 0.10s =====\n"], "test-one: 1 passed, 0 failed"),
    ]],
    pytest.param(dict(planned=[("py", "pkg")], lines={"pkg": ["2 passed, 1 skipped in 0.10s\n"]}, target="pkg", contains=["ok   pkg (0.0 s)"], last="test-one: 1 passed, 0 failed"), id="passed-and-skipped"),
    pytest.param(dict(planned=[("py", "pkg"), ("sh", "test.sh")], lines={"pkg": ["89 skipped in 1.20s\n"]}, target="pkg", contains=["ok   test.sh (0.0 s)"], last="test-one: 1 passed, 0 failed"), id="skipped-and-shell"),
    pytest.param(dict(planned=[("py", "pkg")], lines={"pkg": ["first line\n", "second line\n", "1 passed in 0.10s\n"]}, target="pkg", full=["test-one: run py3 -m pytest -q pkg", "first line", "second line", "1 passed in 0.10s", "ok   pkg (0.0 s)", "test-one: 1 passed, 0 failed"]), id="output-order"),
    pytest.param(dict(planned=[("py", "pkg")], codes={"pkg": 1}, lines={"pkg": ["89 skipped in 1.20s\n"]}, target="pkg", rc=1, contains=["FAIL pkg (exit 1, 0.0 s)"], last="test-one: 0 passed, 1 failed: pkg"), id="failure-and-skipped"),
    pytest.param(dict(planned=[("sh", "before.sh"), ("py", A), ("py", "pkg"), ("script", "check.py"), ("py", B), ("sh", "after.sh")], cwd="/repo",
                      calls=[(["bash", "before.sh"], Path("/repo"), ENV), (["py3", "-m", "pytest", "-q", "--continue-on-collection-errors", A, B], Path("/repo"), ENV), (["py3", "-m", "pytest", "-q", "pkg"], Path("/repo"), ENV), (["py3", "check.py"], Path("/repo"), ENV), (["bash", "after.sh"], Path("/repo"), ENV)], last="test-one: 5 passed, 0 failed"), id="batch-position"),
    pytest.param(dict(planned=[("py", "tests/unit/test_x.py"), ("py", "zone/tests/integration/test_x.py"), ("py", "tests/unit/test_y.py")],
                      calls=[(["py3", "-m", "pytest", "-q", "--continue-on-collection-errors", "tests/unit/test_x.py", "tests/unit/test_y.py"], Path("/r"), ENV), (["py3", "-m", "pytest", "-q", "zone/tests/integration/test_x.py"], Path("/r"), ENV)], contains=["ok   2 pytest files (0.0 s)", "ok   zone/tests/integration/test_x.py (0.0 s)"], last="test-one: 2 passed, 0 failed"), id="distinct-folders"),
    pytest.param(dict(planned=[("py", A), ("py", B), ("py", C)], codes={A: 1}, lines={A: ["FAILED tests/unit/test_a.py::t - assert\n"]}, rc=1, contains=["FAIL tests/unit/test_a.py (exit 1, 0.0 s)"], last="test-one: 0 passed, 1 failed: tests/unit/test_a.py"), id="first-file-failure"),
    pytest.param(dict(planned=[("py", A), ("sh", "between.sh"), ("py", "tests/unit/./test_a.py")], calls=[(["py3", "-m", "pytest", "-q", A], Path("/r"), ENV), (["bash", "between.sh"], Path("/r"), ENV), (["py3", "-m", "pytest", "-q", "tests/unit/./test_a.py"], Path("/r"), ENV)], contains=["ok   tests/unit/test_a.py (0.0 s)", "ok   tests/unit/./test_a.py (0.0 s)"], last="test-one: 3 passed, 0 failed"), id="duplicate-basename"),
    pytest.param(dict(planned=[("py", A), ("sh", "tests/s.sh"), ("py", "tests/unit/./test_a.py"), ("py", B)], commands=[["py3", "-m", "pytest", "-q", "--continue-on-collection-errors", A, B], ["bash", "tests/s.sh"], ["py3", "-m", "pytest", "-q", "tests/unit/./test_a.py"]]), id="unique-before-duplicate"),
    pytest.param(dict(planned=[("py", A)], calls=[(["py3", "-m", "pytest", "-q", A], Path("/r"), ENV)], full=["test-one: run py3 -m pytest -q tests/unit/test_a.py", "ok   tests/unit/test_a.py (0.0 s)", "test-one: 1 passed, 0 failed"]), id="single-file"),
    pytest.param(dict(planned=PAIR, contains=["ok   2 pytest files (0.0 s)"], last="test-one: 1 passed, 0 failed"), id="passing-batch"),
    pytest.param(dict(planned=PAIR, codes={A: 5}, lines={B: ["1 passed in 0.1s\n"]}, contains=["ok   2 pytest files (0.0 s)"], last="test-one: 1 passed, 0 failed"), id="batch-empty-passing"),
    pytest.param(dict(planned=PAIR, codes={B: 1}, lines={B: ["\x1b[31mFAILED\x1b[0m tests/unit/test_b.py::t - assert 0\n"]}, rc=1, contains=["FAIL tests/unit/test_b.py (exit 1, 0.0 s)"], last="test-one: 0 passed, 1 failed: tests/unit/test_b.py"), id="coloured-failure"),
    pytest.param(dict(planned=PAIR, codes={B: 2}, lines={B: ["collection interrupted\n"]}, rc=1, contains=["FAIL 2 pytest files (exit 2, 0.0 s)"], last="test-one: 0 passed, 1 failed: 2 pytest files"), id="unnamed-failure"),
    pytest.param(dict(planned=PAIR, lines={B: ["2 skipped in 0.10s\n"]}, last="test-one: t: no tests"), id="skipped-batch"),
    pytest.param(dict(planned=PAIR, codes={A: 5, B: 5}, last="test-one: t: no tests"), id="batch-exit-five"),
    pytest.param(dict(planned=[("py", A), ("py", B), ("py", C)], codes={C: 1}, lines={C: ["FAILED tests/unit/test_b.py::test_x - assert\n", "ERROR tests/unit/test_c.py\n", "FAILED tests/unit/test_b.py::test_y - assert\n"]}, rc=1, contains=["FAIL tests/unit/test_b.py tests/unit/test_c.py (exit 1, 0.0 s)"], last="test-one: 0 passed, 1 failed: tests/unit/test_b.py tests/unit/test_c.py"), id="failure-order"),
])
def test_run_planned(runs, capsys, case):
    runs.codes, runs.lines = case.get("codes", {}), case.get("lines", {})
    assert module.run_planned(case["planned"], PYTEST, "py3", Path(case.get("cwd", "/r")), ENV, case.get("target", "t")) == case.get("rc", 0)
    if "calls" in case:
        assert runs.calls == case["calls"]
    if "commands" in case:
        assert [cmd for cmd, _, _ in runs.calls] == case["commands"]
    out = capsys.readouterr().out.splitlines()
    if "full" in case:
        assert out == case["full"]
    for line in case.get("contains", []):
        assert line in out
    if "last" in case:
        assert out[-1] == case["last"]


@pytest.mark.parametrize("error, match, check_output", [
    (OSError("output failed"), "output failed", False), (KeyboardInterrupt(), None, True),
], ids=["output-error", "interrupt"])
def test_pytest_output_failure_kills_before_exit(runs, monkeypatch, capsys, error, match, check_output):
    events = []

    def output():
        yield "pytest started\n"
        raise error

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
    with pytest.raises(type(error), match=match):
        module.run_planned([("py", "pkg")], PYTEST, "py3", Path("/r"), ENV, "pkg")
    assert events == ["kill", "exit"]
    if check_output:
        assert capsys.readouterr().out.splitlines() == ["test-one: run py3 -m pytest -q pkg", "pytest started"]


def test_leg_seconds_on_success_and_failure(runs, monkeypatch, capsys):
    times = iter([10.0, 11.24, 20.0, 22.36])
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: next(times)), raising=False)
    runs.codes = {"tests/b.sh": 3}
    assert module.run_planned([("sh", "tests/a.sh"), ("sh", "tests/b.sh")], PYTEST, "py3", Path("/r"), ENV, "t") == 1
    out = capsys.readouterr().out.splitlines()
    assert "ok   tests/a.sh (1.2 s)" in out
    assert "FAIL tests/b.sh (exit 3, 2.4 s)" in out
    assert out[-1] == "test-one: 1 passed, 1 failed: tests/b.sh"
