# codechi:test zit
import json

import pytest
from dan.buildq.runner import runner_reconcile
from dan.buildq.runner.constants import JOB_RAISES
from dan.buildq.runner.runner import Runner
from dan.model.errors import LockStall
from dan.paths.env_name import env_name
from dan.testing.buildq import child, locked


EMPTY_PROOF = json.dumps(dict(exit=0, inventory=0, answered=0, ran=0, remaining=0,
                              tests=[], refusal=None, findings=[], feedback=[]))


@pytest.mark.parametrize(
    "state, alive, position, expected, ccjin",
    [
        pytest.param("queued", False, None, "broken", False, id="queued-price"),
        pytest.param("running", False, None, "broken", False, id="running-gone"),
        pytest.param("running", True, 1, "running", False, id="running-alive"),
        pytest.param("running", False, None, "done", True, id="running-ccjin-pass"),
    ],
)
def test_tick_settles_stalled_write(ports, tmp_path, monkeypatch, capsys, state, alive, position, expected, ccjin):
    monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_LOCK_WAIT"), "0")
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: alive)
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    job = {"ticket": "stalled", "kind": "run", "class": "dev", "state": state,
           "key": "one pkg", "command": [], "submitted": 1, "started": 1,
           "tool": "tool", "env": {}, "record": None, "pid": 999999,
           "cost": None if state == "queued" else 1, "position": position}
    if ccjin:
        ports.files.write_atomic(q / f"{job['ticket']}.log", EMPTY_PROOF)
        manifest = tmp_path / "team.toml"
        ports.files.write_atomic(manifest, '[land]\njin = 2\n')
        job["env"] = {env_name("CODETEAM_MANIFEST"): str(manifest)}
    path = q / "stalled.json"
    ports.files.write_atomic(path, json.dumps(job))
    original = ports.files.read_bytes(path)
    runner = Runner(ports, q, tmp_path / "queue.toml")
    if ccjin:
        runner.children["stalled"] = child(ports.proc, 0)
    with locked(ports.files, q / ".lock"):
        with pytest.raises(LockStall):
            runner.tick()
        assert ports.files.read_bytes(path) == original
        assert not ports.files.exists(tmp_path / "queue-runner.json")
    runner.tick()
    saved = json.loads(ports.files.read_text(path))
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
def test_tick_settles_repeated_job_errors(ports, tmp_path, monkeypatch, request, changes, exception):
    warm = ports.files.lock(tmp_path / "warm.lock")
    request.addfinalizer(lambda: ports.files.unlock(warm))
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: pid != 999999)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda proc, pid, **_: "cargo")
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    job = {"ticket": "bad", "kind": "slot", "class": "dev", "state": "queued", "team": "bad",
           "key": "one pkg", "command": [], "submitted": 1, "cost": 1,
           "tool": "cargo", "pid": ports.pid, "env": {}, "record": None,
           "worktree": str(tmp_path / "bad-tree")}
    healthy_job = job | {"ticket": "healthy", "team": "healthy", "key": "slot healthy", "cost": None,
                         "worktree": str(tmp_path / "healthy-tree")}
    job.update(changes)
    if changes.get("started") == "bad" or changes.get("command") == [None] and changes.get("cost") == 1:
        job["warm_lock"] = str(tmp_path / "warm.lock")
    bad = q / "bad.json"
    ports.files.write_atomic(bad, json.dumps(job))
    healthy = q / "healthy.json"
    ports.files.write_atomic(healthy, json.dumps(healthy_job))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    if changes.get("stopped") == 20:
        runner.children["bad"] = child(ports.proc, 2)
    assert JOB_RAISES == 3
    for tick in range(JOB_RAISES):
        try:
            runner.tick()
        except Exception as error:
            pytest.fail(f"tick raised {type(error).__name__} for {changes}")
        if tick == 0:
            assert json.loads(ports.files.read_text(healthy))["cost"] is not None
        if tick < JOB_RAISES - 1:
            assert json.loads(ports.files.read_text(bad))["state"] not in ("done", "broken")
    assert json.loads(ports.files.read_text(healthy))["state"] == "running"
    saved = json.loads(ports.files.read_text(bad))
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
def test_tick_skips_nonstring_state_or_class(ports, tmp_path, monkeypatch, field, value):
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: True)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda proc, pid, **_: "cargo")
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    job = {"ticket": "bad", "kind": "slot", "class": "dev", "state": "queued", "team": "bad",
           "key": "slot bad", "command": [], "submitted": 1, "cost": 1,
           "tool": "cargo", "pid": ports.pid, "worktree": str(tmp_path / "bad-tree")}
    bad = q / "bad.json"
    ports.files.write_atomic(bad, json.dumps(job | {field: value}))
    original = ports.files.read_bytes(bad)
    healthy = q / "healthy.json"
    ports.files.write_atomic(healthy, json.dumps(job | {"ticket": "healthy", "team": "healthy",
                                        "worktree": str(tmp_path / "healthy-tree")}))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    runner.tick()
    assert ports.files.read_bytes(bad) == original
    assert json.loads(ports.files.read_text(healthy))["state"] == "running"


@pytest.mark.parametrize("state, exit_code, reason", [
    pytest.param("done", 0, "original done reason", id="done"),
    pytest.param("broken", 7, "original broken reason", id="broken"),
])
def test_tick_keeps_settled_job_that_raises(ports, tmp_path, monkeypatch, state, exit_code, reason):
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: True)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda proc, pid, **_: "cargo")
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    job = {"ticket": "bad", "kind": "slot", "class": "dev", "state": state, "team": "bad",
           "key": "one pkg", "command": [], "submitted": 1, "cost": 1, "finished": "bad",
           "tool": "cargo", "pid": ports.pid, "exit": exit_code, "reason": reason}
    bad = q / "bad.json"
    ports.files.write_atomic(bad, json.dumps(job))
    healthy = q / "healthy.json"
    ports.files.write_atomic(healthy, json.dumps(job | {"ticket": "healthy", "team": "healthy", "state": "queued",
                                        "finished": None, "cost": None}))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    for _ in range(JOB_RAISES + 1):
        try:
            runner.tick()
        except Exception as error:
            pytest.fail(f"tick raised {type(error).__name__} for {state}")
    saved = json.loads(ports.files.read_text(bad))
    assert (saved["state"], saved["exit"], saved["reason"]) == (state, exit_code, reason)
    assert json.loads(ports.files.read_text(healthy))["state"] == "running"


@pytest.mark.parametrize("same_tree, same_port, expected", [
    pytest.param(True, True, "queued", id="same-tree-same-port"),
    pytest.param(True, False, "running", id="same-tree-other-port"),
    pytest.param(False, True, "running", id="other-tree-same-port"),
])
def test_tick_keeps_running_job_with_bad_cost(ports, tmp_path, monkeypatch, same_tree, same_port, expected):
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: True)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda proc, pid, **_: "cargo")
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    job = {"ticket": "bad", "kind": "slot", "class": "dev", "state": "running", "team": "bad",
           "key": "slot shared", "command": [], "submitted": 1, "started": 1, "cost": "x",
           "tool": "cargo", "pid": ports.pid, "worktree": str(tmp_path / "bad-tree")}
    bad = q / "bad.json"
    ports.files.write_atomic(bad, json.dumps(job))
    healthy = q / "healthy.json"
    ports.files.write_atomic(healthy, json.dumps(job | {"ticket": "healthy", "team": "healthy", "state": "queued",
                                        "started": None, "cost": None,
                                        "key": "slot shared" if same_port else "slot other",
                                        "worktree": str(tmp_path / ("bad-tree" if same_tree else "healthy-tree"))}))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    for _ in range(JOB_RAISES + 1):
        try:
            runner.tick()
        except Exception as error:
            pytest.fail(f"tick raised {type(error).__name__} for running cost")
        assert json.loads(ports.files.read_text(bad))["state"] == "running"
        assert json.loads(ports.files.read_text(healthy))["state"] == expected


@pytest.mark.parametrize("alive, expected", [
    pytest.param(True, "running", id="bad-started-process-alive"),
    pytest.param(False, "broken", id="bad-started-process-gone"),
])
def test_tick_handles_running_job_with_bad_started(ports, tmp_path, monkeypatch, alive, expected):
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: alive if pid == 999999 else True)
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda proc, pid, **_: "cargo")
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    job = {"ticket": "bad", "kind": "run", "class": "dev", "state": "running", "team": "bad",
           "key": "one pkg", "command": [], "submitted": 1, "started": "bad", "cost": 1,
           "tool": "cargo", "pid": 999999, "env": {}, "record": None,
           "worktree": str(tmp_path / "bad-tree")}
    bad = q / "bad.json"
    ports.files.write_atomic(bad, json.dumps(job))
    healthy = q / "healthy.json"
    ports.files.write_atomic(healthy, json.dumps(job | {"ticket": "healthy", "kind": "slot", "team": "healthy",
                                        "state": "queued", "started": None, "cost": None, "pid": ports.pid,
                                        "worktree": str(tmp_path / "healthy-tree")}))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    for _ in range(JOB_RAISES + 1):
        try:
            runner.tick()
        except Exception as error:
            pytest.fail(f"tick raised {type(error).__name__}: {error}")
    assert json.loads(ports.files.read_text(bad))["state"] == expected
    assert json.loads(ports.files.read_text(healthy))["state"] == "running"


def test_tick_recovers_pid_write_stall_with_live_child(ports, tmp_path, monkeypatch):
    monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_LOCK_WAIT"), "0")
    monkeypatch.setattr(ports.rules, "tree_cpu", lambda *args, **kwargs: {})
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    path = q / "stalled.json"
    ports.files.write_atomic(path, json.dumps({"ticket": "stalled", "kind": "run", "class": "dev", "state": "queued",
                                "key": "one pkg", "command": [], "submitted": 1, "cost": 1,
                                "tool": "tool", "env": {}, "record": None}))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    tokens = []
    pid = child(ports.proc, 0, duration=60)
    try:
        def spawn(job):
            tokens.append(ports.files.lock(q / ".lock"))
            return pid
        monkeypatch.setattr(runner, "spawn", spawn)
        with pytest.raises(LockStall):
            runner.tick()
        assert json.loads(ports.files.read_text(path))["state"] == "running"
    finally:
        ports.files.unlock(tokens.pop())
    runner.tick()
    saved = json.loads(ports.files.read_text(path))
    assert (saved["state"], saved["pid"]) == ("running", pid)


@pytest.mark.parametrize("state, exit_code", [("done", 0), ("broken", 4)])
def test_tick_prunes_settled_child_bookkeeping(world, runner, ports, state, exit_code):
    pid = child(ports.proc, 0, duration=60)
    world.put("T", state="running", pid=pid, started=ports.clock.now(), cost=1)
    runner.children["T"] = pid
    runner.hang_settings["T"] = (10.0, 1.0)
    runner.tick()
    assert "T" in runner.watches
    runner.exits["T"] = exit_code
    world.write(world.q / "T.json", world.read("T") | {
        "state": state, "exit": exit_code, "reason": "settled", "finished": 1})
    runner.tick()
    assert not ports.files.exists(world.q / "T.json")
    assert "T" not in runner.children
    assert "T" not in runner.exits
    assert "T" not in runner.watches
    assert "T" not in runner.hang_settings


@pytest.mark.parametrize("ccjin", [
    pytest.param(False, id="finish-raises"),
    pytest.param(True, id="ccjin-pass"),
])
def test_tick_keeps_raising_child_until_it_exits(ports, tmp_path, monkeypatch, ccjin):
    monkeypatch.setattr(ports.rules, "tree_cpu", lambda *args, **kwargs: {})
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    path = q / "bad.json"
    job = {"ticket": "bad", "kind": "run", "class": "dev", "state": "running",
           "key": "one pkg", "command": [], "submitted": 1, "started": 1,
           "cost": 1, "tool": "tool", "env": {}, "record": None, "pid": 4242}
    if ccjin:
        ports.files.write_atomic(q / f"{job['ticket']}.log", EMPTY_PROOF)
        manifest = tmp_path / "team.toml"
        ports.files.write_atomic(manifest, '[land]\njin = 2\n')
        job.update(started="bad", env={env_name("CODETEAM_MANIFEST"): str(manifest)})
    else:
        job["stopped"] = "bad"
    ports.files.write_atomic(path, json.dumps(job))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    pid = child(ports.proc, 0 if ccjin else 2, duration=30)
    runner.children["bad"] = pid
    for _ in range(JOB_RAISES + 1):
        runner.tick()
        assert json.loads(ports.files.read_text(path))["state"] == "running"
        assert runner.children.get("bad") == pid
    ports.clock.sleep(30)
    runner.tick()
    saved = json.loads(ports.files.read_text(path))
    if ccjin:
        assert (saved["state"], saved.get("result"), saved["exit"]) == ("done", "PASS", 0)
    else:
        assert saved["state"] == "broken"
        assert "KeyError" in saved["reason"]
        assert (saved["exit"], saved["exit_reason"]) == (2, None)
