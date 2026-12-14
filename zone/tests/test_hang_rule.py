import importlib.machinery
import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest
from dan.buildq.process_table import tree_cpu
from dan.timefmt.cputime import parse_cputime

ROOT = Path(__file__).resolve().parents[2]


def load_file(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def hang():
    return load_file("hang_rule_under_test", ROOT / "share" / "codeteam_hang.py")


@pytest.mark.parametrize("env, expected", [
    pytest.param({}, (600.0, 1.0), id="defaults"),
    pytest.param({"CODETEAM_HANG_WINDOW": "25.5", "CODETEAM_HANG_CPU_PCT": "3.5"},
                 (25.5, 3.5), id="both-values"),
    # One loop body (share/codeteam_hang_settings.py) checks both variables.
    *[pytest.param({"CODETEAM_HANG_WINDOW": bad, "CODETEAM_HANG_CPU_PCT": "4"},
                   (600.0, 4.0), id=f"window-{bad}")
      for bad in ("not-a-number", "nan", "inf", "0", "-2")],
])
def test_settings(hang, env, expected):
    assert hang.settings(env) == expected


@pytest.mark.parametrize("text, seconds", [
    ("1:02.50", 62.5),
    ("1:00:00.00", 3600.0),
    ("2-01:00:00", 176400.0),
])
def test_parse_cputime(text, seconds):
    assert parse_cputime(text) == seconds


@pytest.fixture
def process_table():
    table = {10: (1, 0.0), 11: (10, 0.0), 12: (11, 0.0),
             13: (10, 0.0), 14: (13, 0.0), 20: (1, 0.0)}
    return table


@pytest.mark.parametrize("root, exclude, expected", [
    pytest.param(10, (), {10, 11, 12, 13, 14}, id="descendants"),
    pytest.param(10, (11,), {10, 13, 14}, id="excluded-subtree"),
    pytest.param(99, (), None, id="missing-root"),
])
def test_tree_cpu(process_table, root, exclude, expected):
    result = tree_cpu(root, process_table, exclude, sample=lambda pid: process_table[pid][1])
    assert (set(result) if result is not None else None) == expected


@pytest.mark.parametrize("pct, start, watch_output, events, at, is_hung", [
    pytest.param(1, 10, True, [("sample", 109, {10: 0.0})], 109, False, id="idle-before-full-window"),
    pytest.param(1, 0, True, [("sample", 100, {10: 0.0}), ("output", 50)], 100, False, id="recent-output"),
    pytest.param(1, 0, True, [("sample", t, {1000 + t: 0.05}) for t in range(1, 101)], 100, False,
                 id="short-lived-busy-workers"),
    pytest.param(1, 0, True, [("sample", 100, {10: 0.9})], 100, True, id="cpu-below-1-pct"),
    pytest.param(5, 0, True, [("sample", 100, {10: 1.5})], 100, True, id="cpu-below-5-pct"),
    pytest.param(5, 0, True, [("sample", 100, {10: 5.0})], 100, False, id="cpu-at-5-pct-is-not-below"),
    pytest.param(1, 0, True, [("sample", 50, None), ("sample", 100, {10: 0.0})], 100, False, id="unknown-sample"),
    pytest.param(1, 0, True, [("sample", 1, {10: 0.0})], 250, False, id="no-sample-in-trailing-window"),
    pytest.param(1, 0, True, [("sample", 1, None), ("sample", 101, {10: 0.0})], 101, True,
                 id="expired-unknown-sample"),
    pytest.param(1, 0, False, [("sample", 100, {10: 0.0}), ("output", 99)], 100, True, id="output-ignored"),
])
def test_hang_watch(hang, pct, start, watch_output, events, at, is_hung):
    watch = hang.HangWatch(100, pct, start, watch_output=watch_output)
    for kind, *args in events:
        getattr(watch, kind)(*args)
    reason = watch.hung(at)
    assert reason.startswith("hung:") if is_hung else reason is None


@pytest.mark.parametrize("duration, window, expected", [(2.5, 100, 0), (21, 3, None)])
def test_hang_wait(hang, duration, window, expected):
    from types import SimpleNamespace

    from dan.fakes.clock import FakeClock
    from dan.fakes.proc import FakeProc
    from dan.model.process import Result
    from dan.zone.hang_wait import hang_wait

    clock = FakeClock()
    proc = FakeProc(clock)
    proc.programs["test"] = lambda call: (duration, Result(0))
    pid = proc.start_job(["test"])
    proc.wait = Mock(wraps=proc.wait)
    rc, reason = hang_wait(pid, hang.HangWatch(window, 1, 0), clock.monotonic,
                           lambda: {10: 0.0}, 1, ports=SimpleNamespace(proc=proc))
    assert proc.wait.call_count == 3
    assert rc == expected
    if expected is None:
        assert isinstance(reason, str) and reason.startswith("hung:")
        assert clock.monotonic() == 3
    else:
        assert reason is None
        assert clock.monotonic() == 2.5
