"""run_side_by_side runs commands at most `workers` at once and reports each as one block (wo-zone-validate-parallel).

Pure code: every test injects a fake `run`, a StringIO `out` and a fake clock; no process starts.
"""
import importlib.util
import io
import sys
import threading
from pathlib import Path
from unittest.mock import patch

import pytest

spec = importlib.util.spec_from_file_location(
    "run_side_by_side_unit", Path(__file__).resolve().parents[2] / "bin/land_v55/run_side_by_side.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
run_side_by_side = mod.run_side_by_side

BOUND = 10  # seconds a barrier waits before breaking, so broken code fails instead of hanging


class Tracker:
    """A fake run that records the start order and the most commands it saw running at once."""

    def __init__(self, barrier=None, codes=None):
        self.lock = threading.Lock()
        self.started, self.now, self.most = [], 0, 0
        self.barrier, self.codes = barrier, codes or {}

    def __call__(self, command, write):
        with self.lock:
            self.started.append(command)
            self.now += 1
            self.most = max(self.most, self.now)
        if self.barrier:
            self.barrier.wait(BOUND)
        with self.lock:
            self.now -= 1
        return self.codes.get(command, 0)


class Timed:
    """A fake run for one worker: each command writes its chunks and moves the fake clock on by its seconds."""

    def __init__(self, script):
        self.script, self.time = script, 0.0

    def __call__(self, command, write):
        chunks, seconds, rc = self.script[command]
        for chunk in chunks:
            write(chunk)
        self.time += seconds
        return rc

    def clock(self):
        return self.time


def test_one_worker_starts_commands_in_given_order_one_at_a_time():
    run = Tracker()
    assert run_side_by_side(["c", "a", "b", "d"], workers=1, run=run, out=io.StringIO(), clock=lambda: 0.0)
    assert run.started == ["c", "a", "b", "d"]
    assert run.most == 1


def test_workers_run_together_and_never_more():
    run = Tracker(barrier=threading.Barrier(3))
    assert run_side_by_side([f"c{i}" for i in range(6)], workers=3, run=run, out=io.StringIO(), clock=lambda: 0.0)
    assert run.most == 3
    assert sorted(run.started) == ["c0", "c1", "c2", "c3", "c4", "c5"]


def test_default_workers_is_half_the_cores():
    run = Tracker(barrier=threading.Barrier(9))
    with patch.object(mod.os, "cpu_count", return_value=18):
        assert run_side_by_side([f"c{i}" for i in range(18)], run=run, out=io.StringIO(), clock=lambda: 0.0)
    assert run.most == 9


@pytest.mark.parametrize("cores", [1, None])
def test_default_workers_is_at_least_one(cores):
    run = Tracker()
    with patch.object(mod.os, "cpu_count", return_value=cores):
        assert run_side_by_side(["a", "b", "c"], run=run, out=io.StringIO(), clock=lambda: 0.0)
    assert run.started == ["a", "b", "c"]
    assert run.most == 1


def test_pass_and_fail_lines_follow_each_block_and_a_failure_does_not_stop_the_rest():
    run = Timed({
        "echo a": (["a", "\n"], 3, 0),
        "false": (["oops"], 5, 1),
        "echo b": (["b\n"], 2, 0),
    })
    out = io.StringIO()
    assert run_side_by_side(["echo a", "false", "echo b"], workers=1, run=run, out=out, clock=run.clock) is False
    assert out.getvalue() == (
        "a\nPASS echo a (exit 0, 3 s)\n"
        "oops\nFAIL false (exit 1, 5 s)\n"
        "b\nPASS echo b (exit 0, 2 s)\n"
        "FAIL side by side: 1 of 3 failed: false\n"
    )


def test_all_passed_summary_and_silent_command_has_only_its_line():
    run = Timed({"x": ([], 3, 0), "y": (["out\n"], 5, 0)})
    out = io.StringIO()
    assert run_side_by_side(["x", "y"], workers=1, run=run, out=out, clock=run.clock) is True
    assert out.getvalue() == (
        "PASS x (exit 0, 3 s)\n"
        "out\nPASS y (exit 0, 5 s)\n"
        "all passed  side by side: 2 commands (8 s)\n"
    )


def test_blocks_never_interleave():
    barrier = threading.Barrier(2)

    def run(command, write):
        write(f"{command}1\n")
        barrier.wait(BOUND)
        write(f"{command}2\n")
        return 0

    out = io.StringIO()
    assert run_side_by_side(["x", "y"], workers=2, run=run, out=out, clock=lambda: 0.0)
    text = out.getvalue()
    assert "x1\nx2\nPASS x (exit 0, 0 s)\n" in text
    assert "y1\ny2\nPASS y (exit 0, 0 s)\n" in text
    assert text.endswith("all passed  side by side: 2 commands (0 s)\n")


def test_failed_commands_are_summarised_in_given_order_not_finish_order():
    f2_done = threading.Event()

    def run(command, write):
        if command == "f1":
            f2_done.wait(BOUND)
        if command == "f2":
            f2_done.set()
        return {"f1": 2, "ok": 0, "f2": 7}[command]

    out = io.StringIO()
    assert run_side_by_side(["f1", "ok", "f2"], workers=2, run=run, out=out, clock=lambda: 0.0) is False
    text = out.getvalue()
    assert text.index("FAIL f2 (exit 7, 0 s)") < text.index("FAIL f1 (exit 2, 0 s)")
    assert text.endswith("FAIL side by side: 2 of 3 failed: f1, f2\n")


def test_empty_list_passes_and_writes_nothing():
    run = Tracker()
    out = io.StringIO()
    assert run_side_by_side([], run=run, out=out, clock=lambda: 0.0) is True
    assert out.getvalue() == ""
    assert run.started == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
