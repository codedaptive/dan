import fcntl
import json

import pytest

from buildq.runner import runner_reconcile
from buildq.runner.lock_stall import LockStall


@pytest.mark.parametrize("case", [
    pytest.param("fresh-record", id="fresh-record-two-stalls"),
    pytest.param("slot-gone", id="slot-gone-after-stall"),
    pytest.param("already-done", id="done-on-disk-after-stall"),
])
def test_tick_settles_stalled_running_job(buildq, tmp_path, monkeypatch, case):
    monkeypatch.setenv("CODETEAM_BUILDQ_LOCK_WAIT", "0")
    alive = [case != "fresh-record"]
    monkeypatch.setattr(runner_reconcile, "pid_alive", lambda pid, started=None: alive[0])
    monkeypatch.setattr(runner_reconcile, "ps_command", lambda pid: "cargo")
    monkeypatch.setattr(runner_reconcile.codeteam_hang, "_process_table", lambda: {})
    q = tmp_path / "queue"
    q.mkdir()
    path = q / "stalled.json"
    record = tmp_path / "record.json"
    job = {"ticket": "stalled", "kind": "run" if case == "fresh-record" else "slot",
           "class": "dev", "state": "running", "key": "one pkg", "command": [],
           "submitted": 1, "started": 1, "tool": "cargo", "env": {}, "pid": 999999,
           "cost": 1, "position": None if case == "fresh-record" else 1,
           "record": str(record) if case == "fresh-record" else None, "record_mtime": 1}
    path.write_text(json.dumps(job))
    if case == "fresh-record":
        record.write_text(json.dumps({"result": "PASS", "exit": 0, "cpu_seconds": 2, "seconds": 3}))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    with (q / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for _ in range(2 if case == "fresh-record" else 1):
            with pytest.raises(LockStall):
                runner.tick()
        if case == "already-done":
            path.write_text(json.dumps(job | {"state": "done", "exit": 0, "result": "PASS"}))
            # the decision's listing predates that write, so only the settle's expect="running" keeps it done
            monkeypatch.setattr(runner.queue, "all", lambda: [dict(job)])
        alive[0] = False
        fcntl.flock(lock, fcntl.LOCK_UN)
    runner.tick()
    saved = json.loads(path.read_text())
    if case == "fresh-record":
        assert (saved["state"], saved["result"]) == ("done", "PASS")
        assert len((q.parent / "queue-history.jsonl").read_text().splitlines()) == 1
    elif case == "slot-gone":
        assert (saved["state"], saved["exit"]) == ("broken", "unknown")
        assert "Q/.lock" in saved["reason"]
        assert "Q/.lock" in saved["exit_reason"]
    else:
        assert (saved["state"], saved["exit"], saved["result"]) == ("done", 0, "PASS")
