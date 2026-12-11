import fcntl
import json
import time

import pytest

from buildq.runner import main as main_module


def job(ticket, state):
    return {"ticket": ticket, "kind": "run", "class": "dev", "state": state,
            "key": "k", "command": [], "submitted": 1, "tool": "unused", "record": None,
            "env": {"JOBENV_FAKE": "x"}}


def put(q, value):
    (q / (value["ticket"] + ".json")).write_text(json.dumps(value))


def read(q, ticket):
    return json.loads((q / (ticket + ".json")).read_text())


@pytest.mark.parametrize("state", ["done", "broken"])
def test_runner_settle_writes_empty_env(buildq, tmp_path, state):
    value = job("T", "running")
    put(tmp_path, value)
    buildq.Runner(tmp_path, tmp_path / "queue.toml").settle(value, state, reason="example")
    saved = read(tmp_path, "T")
    assert (saved["state"], saved["env"], saved["reason"], saved["ticket"]) == (state, {}, "example", "T")


def test_queue_update_returns_and_writes_empty_settled_env(buildq, tmp_path):
    put(tmp_path, job("T", "running"))
    updated = buildq.Queue(tmp_path).update("T", {"state": "done"}, expect="running")
    assert updated["env"] == {}
    assert read(tmp_path, "T")["env"] == {}


def test_runner_start_keeps_running_env(buildq, tmp_path, monkeypatch):
    value = job("T", "queued")
    put(tmp_path, value)
    runner = buildq.Runner(tmp_path, tmp_path / "queue.toml")
    spawned = []

    def spawn(job):
        spawned.append(time.time())
        return type("Child", (), {"pid": 123})()

    monkeypatch.setattr(runner, "spawn", spawn)
    runner.start(value)
    saved = read(tmp_path, "T")
    assert saved["state"] == "running"
    assert saved["env"] == {"JOBENV_FAKE": "x"}
    assert saved["pid"] == 123
    assert saved["started"] >= spawned[0]


def test_once_startup_cleans_settled_records_before_tick_under_lock(buildq, held, tmp_path, monkeypatch):
    q = tmp_path / "queue"
    q.mkdir()
    for ticket, state in [("D", "done"), ("B", "broken"), ("Q", "queued")]:
        put(q, job(ticket, state))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(q))
    monkeypatch.setenv("CODETEAM_QUEUE_CONF", str(tmp_path / "queue.toml"))
    monkeypatch.setattr(buildq.os, "chdir", lambda path: None)
    held_locks = []
    take_lock = buildq.take_runner_lock
    observed = []
    monkeypatch.setattr(main_module, "take_runner_lock",
                        lambda q, wait: held_locks.append(take_lock(q, wait)) or held_locks[-1])
    monkeypatch.setattr(buildq.Runner, "tick", lambda runner: observed.append(
        (held(q), read(q, "D")["env"], read(q, "B")["env"], read(q, "Q")["env"])) or False)
    try:
        assert buildq.main(["--once"]) == 0
    finally:
        for fd in held_locks:
            if fd is not None:
                buildq.os.close(fd)
    assert observed == [(True, {}, {}, {"JOBENV_FAKE": "x"})]


def test_once_startup_continues_when_settled_env_lock_stalls(buildq, tmp_path, monkeypatch, capsys):
    q = tmp_path / "queue"
    q.mkdir()
    put(q, job("D", "done"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(q))
    monkeypatch.setenv("CODETEAM_QUEUE_CONF", str(tmp_path / "queue.toml"))
    monkeypatch.setenv("CODETEAM_BUILDQ_LOCK_WAIT", "0")
    monkeypatch.setattr(buildq.os, "chdir", lambda path: None)
    held_locks = []
    take_lock = buildq.take_runner_lock
    observed = []
    monkeypatch.setattr(main_module, "take_runner_lock",
                        lambda q, wait: held_locks.append(take_lock(q, wait)) or held_locks[-1])
    monkeypatch.setattr(buildq.Runner, "tick", lambda runner: observed.append(True) or False)
    try:
        with (q / ".lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            assert buildq.main(["--once"]) == 0
    finally:
        for fd in held_locks:
            if fd is not None:
                buildq.os.close(fd)
    assert observed == [True]
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert "Q/.lock" in lines[0]
