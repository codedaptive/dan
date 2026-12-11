import fcntl
import json
import os
from types import SimpleNamespace

import pytest

from buildq.runner import runner_reconcile
from buildq.runner.constants import JOB_RAISES
from buildq.runner.lock_stall import LockStall


@pytest.mark.parametrize(
    "state, alive, position, expected, ccjin",
    [
        pytest.param("queued", False, None, "broken", False, id="queued-price"),
        pytest.param("running", False, None, "broken", False, id="running-gone"),
        pytest.param("running", True, 1, "running", False, id="running-alive"),
        pytest.param("running", False, None, "done", True, id="running-ccjin-pass"),
    ],
)
def test_tick_settles_stalled_write(buildq, tmp_path, monkeypatch, capsys, state, alive, position, expected, ccjin):
    monkeypatch.setenv("CODETEAM_BUILDQ_LOCK_WAIT", "0")
    monkeypatch.setattr(runner_reconcile, "pid_alive", lambda pid, started=None: alive)
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "_process_table", lambda: {})
    q = tmp_path / "queue"
    q.mkdir()
    job = {"ticket": "stalled", "kind": "run", "class": "dev", "state": state,
           "key": "one pkg", "command": [], "submitted": 1, "started": 1,
           "tool": "tool", "env": {}, "record": None, "pid": 999999,
           "cost": None if state == "queued" else 1, "position": position}
    if ccjin:
        manifest = tmp_path / "team.toml"
        manifest.write_text('[land]\nroot_files = ["jin.toml"]\n')
        job["env"] = {"CODETEAM_MANIFEST": str(manifest)}
    path = q / "stalled.json"
    path.write_text(json.dumps(job))
    original = path.read_bytes()
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    if ccjin:
        runner.children["stalled"] = SimpleNamespace(pid=999999, poll=lambda: 0)
    with (q / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(LockStall):
            runner.tick()
        assert path.read_bytes() == original
        assert not (tmp_path / "queue-runner.json").exists()
        fcntl.flock(lock, fcntl.LOCK_UN)
    runner.tick()
    saved = json.loads(path.read_text())
    assert saved["state"] == expected
    if expected == "broken":
        assert "Q/.lock" in saved["reason"]
    elif ccjin:
        assert (saved["result"], saved["exit"]) == ("PASS", 0)
    else:
        assert any("stalled" in line and "keeps running" in line for line in capsys.readouterr().err.splitlines())


@pytest.mark.parametrize(
    "changes, exception",
    [
        pytest.param({"kind": "run", "state": "running", "pid": 999999, "stopped": 20},
                     "KeyError", id="reconcile-exited-child"),
        pytest.param({"kind": "run", "key": "", "command": [None], "cost": None}, "TypeError", id="price"),
        pytest.param({"kind": "run", "key": "", "command": [None], "cost": 1}, "TypeError", id="hold-log"),
        pytest.param({"started": "bad"}, "TypeError", id="start-order"),
        pytest.param({"kind": "run", "test_flags": 7}, "TypeError", id="start"),
        pytest.param({"team": ["bad"]}, "team", id="queued-team-list"),
        pytest.param({"worktree": ["bad"]}, "worktree", id="queued-worktree-list"),
        pytest.param({"worktree": 7}, "worktree", id="queued-worktree-number"),
        pytest.param({"cost": "x"}, "cost", id="queued-cost-string"),
        pytest.param({"cost": True}, "cost", id="queued-cost-bool"),
        pytest.param({"started": True}, "started", id="queued-started-bool"),
        pytest.param({"finished": "bad"}, "finished", id="queued-finished-string"),
        pytest.param({"finished": True}, "finished", id="queued-finished-bool"),
    ],
)
def test_tick_settles_repeated_job_errors(buildq, tmp_path, monkeypatch, request, changes, exception):
    warm = (tmp_path / "warm.lock").open("w")
    request.addfinalizer(warm.close)
    fcntl.flock(warm, fcntl.LOCK_EX)
    monkeypatch.setattr(runner_reconcile, "pid_alive", lambda pid, started=None: pid != 999999)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda pid: "cargo")
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "_process_table", lambda: {})
    q = tmp_path / "queue"
    q.mkdir()
    job = {"ticket": "bad", "kind": "slot", "class": "dev", "state": "queued", "team": "bad",
           "key": "one pkg", "command": [], "submitted": 1, "cost": 1,
           "tool": "cargo", "pid": os.getpid(), "env": {}, "record": None,
           "worktree": str(tmp_path / "bad-tree")}
    healthy_job = job | {"ticket": "healthy", "team": "healthy", "key": "slot healthy", "cost": None,
                         "worktree": str(tmp_path / "healthy-tree")}
    job.update(changes)
    if changes.get("started") == "bad" or changes.get("command") == [None] and changes.get("cost") == 1:
        job["warm_lock"] = str(tmp_path / "warm.lock")
    bad = q / "bad.json"
    bad.write_text(json.dumps(job))
    healthy = q / "healthy.json"
    healthy.write_text(json.dumps(healthy_job))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    if changes.get("stopped") == 20:
        runner.children["bad"] = SimpleNamespace(poll=lambda: 2, pid=999999)
    assert JOB_RAISES == 3
    for tick in range(JOB_RAISES):
        try:
            runner.tick()
        except Exception as error:
            pytest.fail(f"tick raised {type(error).__name__} for {changes}")
        if tick == 0:
            assert json.loads(healthy.read_text())["cost"] is not None
        if tick < JOB_RAISES - 1:
            assert json.loads(bad.read_text())["state"] not in ("done", "broken")
    assert json.loads(healthy.read_text())["state"] == "running"
    saved = json.loads(bad.read_text())
    assert saved["state"] == "broken"
    assert exception in saved["reason"]
    if changes.get("stopped") == 20:
        assert (saved["exit"], saved["exit_reason"]) == (2, None)
    else:
        assert saved["exit"] == "unknown"
        assert saved["exit_reason"] == "the job never started"


@pytest.mark.parametrize("field, value", [
    pytest.param("state", ["queued"], id="state-list"),
    pytest.param("state", None, id="state-null"),
    pytest.param("class", ["dev"], id="class-list"),
    pytest.param("class", None, id="class-null"),
])
def test_tick_skips_nonstring_state_or_class(buildq, tmp_path, monkeypatch, field, value):
    monkeypatch.setattr(runner_reconcile, "pid_alive", lambda pid, started=None: True)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda pid: "cargo")
    q = tmp_path / "queue"
    q.mkdir()
    job = {"ticket": "bad", "kind": "slot", "class": "dev", "state": "queued", "team": "bad",
           "key": "slot bad", "command": [], "submitted": 1, "cost": 1,
           "tool": "cargo", "pid": os.getpid(), "worktree": str(tmp_path / "bad-tree")}
    bad = q / "bad.json"
    bad.write_text(json.dumps(job | {field: value}))
    original = bad.read_bytes()
    healthy = q / "healthy.json"
    healthy.write_text(json.dumps(job | {"ticket": "healthy", "team": "healthy",
                                        "worktree": str(tmp_path / "healthy-tree")}))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    runner.tick()
    assert bad.read_bytes() == original
    assert json.loads(healthy.read_text())["state"] == "running"


@pytest.mark.parametrize("state, exit_code, reason", [
    pytest.param("done", 0, "original done reason", id="done"),
    pytest.param("broken", 7, "original broken reason", id="broken"),
])
def test_tick_keeps_settled_job_that_raises(buildq, tmp_path, monkeypatch, state, exit_code, reason):
    monkeypatch.setattr(runner_reconcile, "pid_alive", lambda pid, started=None: True)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda pid: "cargo")
    q = tmp_path / "queue"
    q.mkdir()
    job = {"ticket": "bad", "kind": "slot", "class": "dev", "state": state, "team": "bad",
           "key": "one pkg", "command": [], "submitted": 1, "cost": 1, "finished": "bad",
           "tool": "cargo", "pid": os.getpid(), "exit": exit_code, "reason": reason}
    bad = q / "bad.json"
    bad.write_text(json.dumps(job))
    healthy = q / "healthy.json"
    healthy.write_text(json.dumps(job | {"ticket": "healthy", "team": "healthy", "state": "queued",
                                        "finished": None, "cost": None}))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    for _ in range(JOB_RAISES + 1):
        try:
            runner.tick()
        except Exception as error:
            pytest.fail(f"tick raised {type(error).__name__} for {state}")
    saved = json.loads(bad.read_text())
    assert (saved["state"], saved["exit"], saved["reason"]) == (state, exit_code, reason)
    assert json.loads(healthy.read_text())["state"] == "running"


@pytest.mark.parametrize("same_tree, same_port, expected", [
    pytest.param(True, True, "queued", id="same-tree-same-port"),
    pytest.param(True, False, "running", id="same-tree-other-port"),
    pytest.param(False, True, "running", id="other-tree-same-port"),
])
def test_tick_keeps_running_job_with_bad_cost(buildq, tmp_path, monkeypatch, same_tree, same_port, expected):
    monkeypatch.setattr(runner_reconcile, "pid_alive", lambda pid, started=None: True)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda pid: "cargo")
    q = tmp_path / "queue"
    q.mkdir()
    job = {"ticket": "bad", "kind": "slot", "class": "dev", "state": "running", "team": "bad",
           "key": "slot shared", "command": [], "submitted": 1, "started": 1, "cost": "x",
           "tool": "cargo", "pid": os.getpid(), "worktree": str(tmp_path / "bad-tree")}
    bad = q / "bad.json"
    bad.write_text(json.dumps(job))
    healthy = q / "healthy.json"
    healthy.write_text(json.dumps(job | {"ticket": "healthy", "team": "healthy", "state": "queued",
                                        "started": None, "cost": None,
                                        "key": "slot shared" if same_port else "slot other",
                                        "worktree": str(tmp_path / ("bad-tree" if same_tree else "healthy-tree"))}))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    for _ in range(JOB_RAISES + 1):
        try:
            runner.tick()
        except Exception as error:
            pytest.fail(f"tick raised {type(error).__name__} for running cost")
        assert json.loads(bad.read_text())["state"] == "running"
        assert json.loads(healthy.read_text())["state"] == expected


@pytest.mark.parametrize("alive, expected", [
    pytest.param(True, "running", id="bad-started-process-alive"),
    pytest.param(False, "broken", id="bad-started-process-gone"),
])
def test_tick_handles_running_job_with_bad_started(buildq, tmp_path, monkeypatch, alive, expected):
    monkeypatch.setattr(runner_reconcile, "pid_alive", lambda pid, started=None: alive if pid == 999999 else True)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda pid: "cargo")
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "_process_table", lambda: {})
    q = tmp_path / "queue"
    q.mkdir()
    job = {"ticket": "bad", "kind": "run", "class": "dev", "state": "running", "team": "bad",
           "key": "one pkg", "command": [], "submitted": 1, "started": "bad", "cost": 1,
           "tool": "cargo", "pid": 999999, "env": {}, "record": None,
           "worktree": str(tmp_path / "bad-tree")}
    bad = q / "bad.json"
    bad.write_text(json.dumps(job))
    healthy = q / "healthy.json"
    healthy.write_text(json.dumps(job | {"ticket": "healthy", "kind": "slot", "team": "healthy",
                                        "state": "queued", "started": None, "cost": None, "pid": os.getpid(),
                                        "worktree": str(tmp_path / "healthy-tree")}))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    for _ in range(JOB_RAISES + 1):
        try:
            runner.tick()
        except Exception as error:
            pytest.fail(f"tick raised {type(error).__name__}: {error}")
    assert json.loads(bad.read_text())["state"] == expected
    assert json.loads(healthy.read_text())["state"] == "running"


def test_tick_recovers_pid_write_stall_with_live_child(buildq, tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_BUILDQ_LOCK_WAIT", "0")
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "_process_table", lambda: {})
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "tree_cpu", lambda *args, **kwargs: {})
    q = tmp_path / "queue"
    q.mkdir()
    path = q / "stalled.json"
    path.write_text(json.dumps({"ticket": "stalled", "kind": "run", "class": "dev", "state": "queued",
                                "key": "one pkg", "command": [], "submitted": 1, "cost": 1,
                                "tool": "tool", "env": {}, "record": None}))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    with (q / ".lock").open("w") as lock:
        def spawn(job):
            fcntl.flock(lock, fcntl.LOCK_EX)
            return SimpleNamespace(pid=4242, poll=lambda: None)
        monkeypatch.setattr(runner, "spawn", spawn)
        with pytest.raises(LockStall):
            runner.tick()
        assert json.loads(path.read_text())["state"] == "running"
        fcntl.flock(lock, fcntl.LOCK_UN)
    runner.tick()
    saved = json.loads(path.read_text())
    assert (saved["state"], saved["pid"]) == ("running", 4242)


@pytest.mark.parametrize("ccjin", [
    pytest.param(False, id="finish-raises"),
    pytest.param(True, id="ccjin-pass"),
])
def test_tick_keeps_raising_child_until_it_exits(buildq, tmp_path, monkeypatch, ccjin):
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "_process_table", lambda: {})
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "tree_cpu", lambda *args, **kwargs: {})
    q = tmp_path / "queue"
    q.mkdir()
    path = q / "bad.json"
    job = {"ticket": "bad", "kind": "run", "class": "dev", "state": "running",
           "key": "one pkg", "command": [], "submitted": 1, "started": 1,
           "cost": 1, "tool": "tool", "env": {}, "record": None, "pid": 4242}
    if ccjin:
        manifest = tmp_path / "team.toml"
        manifest.write_text('[land]\nroot_files = ["jin.toml"]\n')
        job.update(started="bad", env={"CODETEAM_MANIFEST": str(manifest)})
    else:
        job["stopped"] = "bad"
    path.write_text(json.dumps(job))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    child = SimpleNamespace(pid=4242, returncode=None)
    child.poll = lambda: child.returncode
    runner.children["bad"] = child
    for _ in range(JOB_RAISES + 1):
        runner.tick()
        assert json.loads(path.read_text())["state"] == "running"
        assert runner.children.get("bad") is child
    child.returncode = 0 if ccjin else 2
    runner.tick()
    saved = json.loads(path.read_text())
    if ccjin:
        assert (saved["state"], saved.get("result"), saved["exit"]) == ("done", "PASS", 0)
    else:
        assert saved["state"] == "broken"
        assert "KeyError" in saved["reason"]
        assert (saved["exit"], saved["exit_reason"]) == (2, None)
