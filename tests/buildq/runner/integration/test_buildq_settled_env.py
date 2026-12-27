# codechi:test zit
import json

import pytest
from dan.buildq.queue import Queue
from dan.buildq.runner import main as main_module
from dan.buildq.runner.runner import Runner
from dan.buildq.runner.take_runner_lock import take_runner_lock
from dan.paths.env_name import env_name
from dan.testing.buildq import job, locked


def put(ports, q, value):
    ports.files.write_atomic(q / (value["ticket"] + ".json"), json.dumps(value))


def read(ports, q, ticket):
    return json.loads(ports.files.read_text(q / (ticket + ".json")))


@pytest.mark.parametrize("state", ["done", "broken"])
def test_runner_settle_writes_empty_env(ports, tmp_path, state):
    value = job("T", state="running", env={"JOBENV_FAKE": "x"})
    put(ports, tmp_path, value)
    Runner(ports, tmp_path, tmp_path / "queue.toml").settle(value, state, reason="example")
    saved = read(ports, tmp_path, "T")
    assert (saved["state"], saved["env"], saved["reason"], saved["ticket"]) == (state, {}, "example", "T")


def test_queue_update_returns_and_writes_empty_settled_env(ports, tmp_path):
    put(ports, tmp_path, job("T", state="running", env={"JOBENV_FAKE": "x"}))
    updated = Queue(ports, tmp_path).update("T", {"state": "done"}, expect="running")
    assert updated["env"] == {}
    assert read(ports, tmp_path, "T")["env"] == {}


def test_runner_start_keeps_running_env(ports, tmp_path, monkeypatch):
    value = job("T", state="queued", env={"JOBENV_FAKE": "x"})
    put(ports, tmp_path, value)
    runner = Runner(ports, tmp_path, tmp_path / "queue.toml")
    spawned = []

    def spawn(job):
        spawned.append(ports.clock.now())
        return 123

    monkeypatch.setattr(runner, "spawn", spawn)
    runner.start(value)
    saved = read(ports, tmp_path, "T")
    assert saved["state"] == "running"
    assert saved["env"] == {"JOBENV_FAKE": "x"}
    assert saved["pid"] == 123
    assert saved["started"] >= spawned[0]


def test_once_startup_cleans_settled_records_before_tick_under_lock(ports, held, tmp_path, monkeypatch):
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    for ticket, state in [("D", "done"), ("B", "broken"), ("Q", "queued")]:
        put(ports, q, job(ticket, state=state, env={"JOBENV_FAKE": "x"}))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_QUEUE_DIR"), str(q))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_QUEUE_CONF"), str(tmp_path / "queue.toml"))
    observed = []
    monkeypatch.setattr(Runner, "tick", lambda runner: observed.append(
        (held(q), read(ports, q, "D")["env"], read(ports, q, "B")["env"], read(ports, q, "Q")["env"])) or False)
    assert main_module.main(ports, ["--once"]) == 0
    assert take_runner_lock(ports, q, False) is not None
    assert observed == [(True, {}, {}, {"JOBENV_FAKE": "x"})]


def test_once_startup_beats_while_waiting_for_queue_lock(ports, tmp_path, monkeypatch):
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    put(ports, q, job("D", state="done", env={"JOBENV_FAKE": "x"}))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_QUEUE_DIR"), str(q))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_QUEUE_CONF"), str(tmp_path / "queue.toml"))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_TICK"), "0.05")
    monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_LOCK_WAIT"), "0.5")
    monkeypatch.setattr(Runner, "tick", lambda runner: False)
    lock = ports.files.lock(q / ".lock")
    beat = tmp_path / "queue-runner.json"
    beats = []
    for delay in (.02, .08):
        ports.clock.call_later(delay, lambda: beats.append(
            json.loads(ports.files.read_text(beat))["beat"] if ports.files.exists(beat) else None))
    ports.clock.call_later(.12, lambda: ports.files.unlock(lock))
    assert main_module.main(ports, ["--once"]) == 0
    assert len(beats) == 2 and all(isinstance(value, (int, float)) for value in beats)
    assert beats[1] > beats[0]
    assert read(ports, q, "D")["env"] == {}


def test_once_startup_continues_when_settled_env_lock_stalls(ports, tmp_path, monkeypatch, capsys):
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    put(ports, q, job("D", state="done", env={"JOBENV_FAKE": "x"}))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_QUEUE_DIR"), str(q))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_QUEUE_CONF"), str(tmp_path / "queue.toml"))
    monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_LOCK_WAIT"), "0")
    observed = []
    monkeypatch.setattr(Runner, "tick", lambda runner: observed.append(True) or False)
    with locked(ports.files, q / ".lock"):
        assert main_module.main(ports, ["--once"]) == 0
    assert take_runner_lock(ports, q, False) is not None
    assert observed == [True]
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert "Q/.lock" in lines[0]
