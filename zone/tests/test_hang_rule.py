import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess

import pytest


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


@pytest.fixture
def zone_tool():
    return load_file("zone_tool_hang_under_test", ROOT / "bin" / "zone-tool")


@pytest.mark.parametrize("env, expected", [
    pytest.param({}, (600.0, 1.0), id="defaults"),
    pytest.param({"CODETEAM_HANG_WINDOW": "25.5", "CODETEAM_HANG_CPU_PCT": "3.5"},
                 (25.5, 3.5), id="both-values"),
    *[pytest.param({"CODETEAM_HANG_WINDOW": bad, "CODETEAM_HANG_CPU_PCT": "4"},
                   (600.0, 4.0), id=f"window-{bad}")
      for bad in ("not-a-number", "nan", "inf", "-inf", "0", "-2")],
    *[pytest.param({"CODETEAM_HANG_WINDOW": "30", "CODETEAM_HANG_CPU_PCT": bad},
                   (30.0, 1.0), id=f"cpu-{bad}")
      for bad in ("not-a-number", "nan", "inf", "-inf", "0", "-2")],
])
def test_settings(hang, env, expected):
    assert hang.settings(env) == expected


@pytest.mark.parametrize("text, seconds", [
    ("0:00.09", 0.09),
    ("1:02.50", 62.5),
    ("1:00:00.00", 3600.0),
    ("2-01:00:00", 176400.0),
])
def test_parse_cputime(hang, text, seconds):
    assert hang.parse_cputime(text) == seconds


@pytest.fixture
def process_table(hang, monkeypatch):
    table = {10: (1, 0.0), 11: (10, 0.0), 12: (11, 0.0),
             13: (10, 0.0), 14: (13, 0.0), 20: (1, 0.0)}
    monkeypatch.setattr(hang, "_rusage_cpu", lambda pid: table[pid][1], raising=False)
    return table


@pytest.mark.parametrize("root, exclude, expected", [
    pytest.param(10, (), {10, 11, 12, 13, 14}, id="descendants"),
    pytest.param(10, (11,), {10, 13, 14}, id="excluded-subtree"),
    pytest.param(99, (), None, id="missing-root"),
])
def test_tree_cpu(hang, process_table, root, exclude, expected):
    result = hang.tree_cpu(root, table=process_table, exclude=exclude)
    assert (set(result) if result is not None else None) == expected


@pytest.mark.parametrize("pct, start, watch_output, events, at, is_hung", [
    pytest.param(1, 0, True, [("sample", 0, {10: 0.0}), ("sample", 100, {10: 0.0})], 100, True,
                 id="idle-after-full-window"),
    pytest.param(1, 10, True, [("sample", 109, {10: 0.0})], 109, False, id="idle-before-full-window"),
    pytest.param(1, 0, True, [("sample", 100, {10: 0.0}), ("output", 50)], 100, False, id="recent-output"),
    pytest.param(1, 0, True, [("sample", t, {1000 + t: 0.05}) for t in range(1, 101)], 100, False,
                 id="short-lived-busy-workers"),
    pytest.param(1, 0, True, [("sample", 100, {10: 0.9})], 100, True, id="cpu-below-1-pct"),
    pytest.param(1, 0, True, [("sample", 100, {10: 1.5})], 100, False, id="cpu-above-1-pct"),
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


class FakeProcess:
    def __init__(self, timeouts):
        self.timeouts = timeouts
        self.calls = 0

    def wait(self, timeout):
        self.calls += 1
        if self.calls > 20:
            raise AssertionError("hang_wait failed to stop")
        if self.calls <= self.timeouts:
            raise subprocess.TimeoutExpired("fake", timeout)
        return 0


def test_hang_wait_returns_exit_code_after_timeouts(hang, zone_tool):
    proc = FakeProcess(2)
    clock = iter([1, 2])
    result = zone_tool.hang_wait(proc, hang.HangWatch(100, 1, 0),
                                 lambda: next(clock), lambda: {10: 0.0}, 1)
    assert result == (0, None)
    assert proc.calls == 3


def test_hang_wait_stops_on_hang(hang, zone_tool):
    proc = FakeProcess(20)
    clock = iter([1, 2, 3, 4, 5])
    rc, reason = zone_tool.hang_wait(proc, hang.HangWatch(3, 1, 0),
                                     lambda: next(clock), lambda: {10: 0.0}, 1)
    assert rc is None
    assert isinstance(reason, str) and reason.startswith("hung:")
    assert proc.calls == 3
