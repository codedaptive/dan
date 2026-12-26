# codechi:test zit
import json
from pathlib import Path

import pytest
from dan.buildq.log_answered import log_answered
from dan.buildq.runner.runner import Runner
from dan.model.process import Result
from dan.testing.buildq import child

PID = 999999
WAIT = "zone-test: a run is already going in this worktree; waiting for its result\n"


@pytest.fixture
def queue(ports, monkeypatch, tmp_path):
    q = tmp_path / "run" / "queue"
    ports.files.ensure_folder(q)
    job = {"ticket": "test-ticket", "kind": "run", "class": "dev", "state": "running", "key": "one zone/tests",
           "command": ["swift", "test"], "submitted": 0, "tool": "zone-tool",
           "env": {"CODETEAM_HANG_WINDOW": "10", "CODETEAM_HANG_CPU_PCT": "1"},
           "record": str(tmp_path / "record.json"), "pid": PID, "started": 0}
    ports.files.write_atomic(q / "test-ticket.json", json.dumps(job))
    runner = Runner(ports, q, q.parent / "queue.toml")
    runner.jobs = {j["ticket"]: j for j in runner.queue.all()}
    kills = []
    monkeypatch.setattr(ports.proc, "kill_tree", lambda pid, sig: kills.append((pid, sig)))
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: True)
    monkeypatch.setitem(ports.env, "CODETEAM_HANG_WINDOW", "1000")
    monkeypatch.setitem(ports.env, "CODETEAM_HANG_CPU_PCT", "50")
    return runner, kills


IDLE = {PID: 0.0}
HANG_ROWS = {
    "silent-idle-run-stops-after-window": (None, "1000", [(t, IDLE, None) for t in range(0, 21, 5)], None, 20),
    "busy-run-is-never-killed": (None, "1000", [(t, {PID: t / 5.0}, None) for t in range(0, 2001, 5)], None, None),
    "growing-log-keeps-idle-run": (None, "1000", [(t, IDLE, "progress\n") for t in range(0, 401, 5)], None, None),
    "recent-unknown-samples-keep-idle-run": (
        None, "1000", [(t, None if t % 15 == 0 else IDLE, None) for t in range(0, 401, 5)], None, None),
    "restart-starts-a-fresh-window": (None, "1000", [(t, IDLE, None) for t in (0, 15, 20, 35, 40)], 20, 40),
    "single-wait-output-keeps-idle-run": (
        None, "1000", [(step * 2.5, IDLE, WAIT) for step in range(81)], None, None),
    "window-not-in-job-ignores-runner-env-and-uses-1200": (
        {"CODETEAM_HANG_CPU_PCT": "1"}, "1",
        [(t, IDLE, None) for t in (0, 10, *range(50, 1201, 50))], None, 1200),
}


@pytest.mark.parametrize("env, runner_window, passes, restart_at, stop_at", HANG_ROWS.values(), ids=HANG_ROWS)
def test_enforce_hang(queue, ports, monkeypatch, env, runner_window, passes, restart_at, stop_at):
    runner, kills = queue
    monkeypatch.setitem(ports.env, "CODETEAM_HANG_WINDOW", runner_window)
    if env is not None:
        runner.write("test-ticket", {"env": env})
    log = runner.q / "test-ticket.log"
    for now, cpu, line in passes:
        if now == restart_at:
            runner = Runner(ports, runner.q, runner.conf)
            runner.jobs = {j["ticket"]: j for j in runner.queue.all()}
        if line:
            ports.files.append(log, line)
        runner.enforce_hang(runner.jobs["test-ticket"], now, cpu)
        stopped = stop_at is not None and now >= stop_at
        assert kills == ([(PID, 15)] if stopped else []), now
        assert ("stopped" in runner.queue.read("test-ticket")) == stopped, now
    if stop_at is not None:
        saved = runner.queue.read("test-ticket")
        assert saved["stopped"] == stop_at
        assert saved["reason"].startswith("hung:")


@pytest.mark.parametrize("state, exit_code, reason", [
    pytest.param("done", 0, "completed", id="done"),
    pytest.param("broken", 4, "creator settled", id="broken"),
])
def test_tick_watches_child_after_settle(world, runner, ports, monkeypatch, state, exit_code, reason):
    pid = child(ports.proc, 0, duration=60)
    world.put("T", state="running", pid=pid, started=ports.clock.now(), cost=1,
              env={"CODETEAM_HANG_WINDOW": "10", "CODETEAM_HANG_CPU_PCT": "1"})
    runner.children["T"] = pid
    kills = []
    monkeypatch.setattr(ports.proc, "kill_tree", lambda target, sig: kills.append((target, sig)))
    monkeypatch.setattr(ports.proc, "cpu_seconds", lambda target: 0.0)
    runner.tick()
    ports.clock.sleep(10)
    runner.tick()
    world.write(world.q / "T.json", world.read("T") | {
        "state": state, "exit": exit_code, "reason": reason, "finished": ports.clock.now()})
    ports.clock.sleep(5)
    runner.tick()
    assert kills == []
    ports.clock.sleep(5)
    runner.tick()
    assert kills == [(pid, 15)]
    saved = world.read("T")
    assert (saved["state"], saved["exit"], saved["reason"]) == (state, exit_code, reason)


@pytest.mark.parametrize("state", ["done", "broken"])
def test_tick_uses_started_hang_settings_after_early_settle(world, runner, ports, monkeypatch, state):
    pid = child(ports.proc, 0, duration=60)
    value = world.put("T", state="queued",
                      env={"CODETEAM_HANG_WINDOW": "10", "CODETEAM_HANG_CPU_PCT": "50"})
    kills = []
    monkeypatch.setattr(runner, "spawn", lambda job: pid)
    monkeypatch.setattr(ports.proc, "kill_tree", lambda target, sig: kills.append((target, sig)))
    begun = ports.clock.monotonic()
    monkeypatch.setattr(ports.proc, "cpu_seconds", lambda target: (ports.clock.monotonic() - begun) / 20)
    runner.start(value)
    assert runner.children["T"] == pid
    runner.settle(world.read("T"), state, expect="running", reason="settled")
    assert (world.read("T")["state"], world.read("T")["env"]) == (state, {})
    ports.clock.sleep(5)
    runner.tick()
    ports.clock.sleep(19)
    runner.tick()
    assert kills == []
    ports.clock.sleep(1)
    runner.tick()
    assert kills == [(pid, 15)]


def test_stopped_run_is_broken_even_with_fresh_pass_record(queue, ports, monkeypatch):
    runner, _ = queue
    record = Path(runner.jobs["test-ticket"]["record"])
    ports.files.write_atomic(record, json.dumps({"result": "PASS", "exit": 0}))
    runner.write("test-ticket", {"stopped": 20, "reason": "hung: silent idle run",
                                 "record_mtime": ports.files.info(record).mtime - 1})
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: False)

    runner.reconcile_run(runner.jobs["test-ticket"], {})

    saved = runner.queue.read("test-ticket")
    assert saved["state"] == "broken"
    assert saved["reason"] == "hung: silent idle run"


def test_spawn_does_not_add_timeout(queue, ports):
    runner, _ = queue
    job = runner.jobs["test-ticket"]
    job["test_flags"] = ["--cached"]
    calls = []
    ports.proc.programs["zone-tool"] = lambda call: (0, Result(0))
    pid = runner.spawn(job)
    calls.append(list(ports.proc.processes[pid].invocation.argv))
    assert calls == [["zone-tool", "test", "--cached", "--", "swift", "test"]]


ANSWER = "zone-test: PASS at 12:00 already recorded for this exact code; not run again\n"
ANSWERED_ROWS = {
    "answer-alone": (ANSWER, True),
    "one-wait-line-then-answer": (WAIT + ANSWER, True),
    "six-wait-lines-then-answer": (WAIT * 6 + ANSWER, True),
    "other-output-before-answer": (WAIT + "test output\n" + ANSWER, False),
    "crlf-wait": (WAIT.replace("\n", "\r\n") + ANSWER, True),
    "empty-log": ("", False),
}


@pytest.mark.parametrize("log, answered", ANSWERED_ROWS.values(), ids=ANSWERED_ROWS)
def test_answered(ports, log, answered):
    path = ports.home / "test-ticket.log"
    ports.files.write_atomic(path, log)
    assert log_answered(ports.files, path, crlf=True) is answered
