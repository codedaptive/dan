# codechi:test zit
import json

import pytest
from dan.buildq.runner import runner_reconcile
from dan.buildq.runner.runner import Runner
from dan.model.errors import LockStall
from dan.paths.env_name import env_name
from dan.testing.buildq import locked


@pytest.mark.parametrize("case", [
    pytest.param("fresh-record", id="fresh-record-two-stalls"),
    pytest.param("slot-gone", id="slot-gone-after-stall"),
    pytest.param("already-done", id="done-on-disk-after-stall"),
])
def test_tick_settles_stalled_running_job(ports, tmp_path, monkeypatch, case):
    monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_LOCK_WAIT"), "0")
    alive = [case != "fresh-record"]
    monkeypatch.setattr(ports.proc, "pid_alive", lambda pid, started=None: alive[0])
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda proc, pid, **_: "cargo")
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    path = q / "stalled.json"
    record = tmp_path / "record.json"
    job = {"ticket": "stalled", "kind": "run" if case == "fresh-record" else "slot",
           "class": "dev", "state": "running", "key": "one pkg", "command": [],
           "submitted": 1, "started": 1, "tool": "cargo", "env": {}, "pid": 999999,
           "cost": 1, "position": None if case == "fresh-record" else 1,
           "record": str(record) if case == "fresh-record" else None, "record_mtime": 1}
    ports.files.write_atomic(path, json.dumps(job))
    if case == "fresh-record":
        ports.files.write_atomic(record, json.dumps({"result": "PASS", "exit": 0, "cpu_seconds": 2, "seconds": 3}))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    with locked(ports.files, q / ".lock"):
        for _ in range(2 if case == "fresh-record" else 1):
            with pytest.raises(LockStall):
                runner.tick()
        if case == "already-done":
            ports.files.write_atomic(path, json.dumps(job | {"state": "done", "exit": 0, "result": "PASS"}))
            # the decision's listing predates that write, so only the settle's expect="running" keeps it done
            monkeypatch.setattr(runner.queue, "all", lambda: [dict(job)])
        alive[0] = False
    runner.tick()
    saved = json.loads(ports.files.read_text(path))
    if case == "fresh-record":
        assert (saved["state"], saved["result"]) == ("done", "PASS")
        assert len(ports.files.read_text(q.parent / "queue-history.jsonl").splitlines()) == 1
    elif case == "slot-gone":
        assert (saved["state"], saved["exit"]) == ("broken", "unknown")
        assert "Q/.lock" in saved["reason"]
        assert "Q/.lock" in saved["exit_reason"]
    else:
        assert (saved["state"], saved["exit"], saved["result"]) == ("done", 0, "PASS")


def test_tick_preserves_creator_settle_after_snapshot(world, runner, ports, monkeypatch):
    world.put("T", state="running", pid=None)
    path = world.q / "T.json"
    read = ports.files.read_text
    settled = []

    def read_with_creator(path_arg, **kwargs):
        text = read(path_arg, **kwargs)
        if path_arg == path and not settled:
            settled.append(True)
            world.write(path, json.loads(text) | {"state": "broken", "exit": 4,
                        "reason": "ccjin prove exited 4: Jin's setup needs creator"})
        return text

    monkeypatch.setattr(ports.files, "read_text", read_with_creator)
    runner.tick()
    saved = world.read("T")
    assert (saved["state"], saved["reason"], saved["exit"]) == (
        "broken", "ccjin prove exited 4: Jin's setup needs creator", 4)
