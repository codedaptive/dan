# codechi:test zit
import json

from dan.buildq.runner.constants import SHARES
from dan.buildq.runner.guard import Guard
from dan.buildq.runner.runner import Runner
from dan.model.queue import Config


def test_buildq_hold_log_freed(ports, tmp_path, capsys, monkeypatch):
    scratch_queue = tmp_path / "queue"
    ports.files.ensure_folder(scratch_queue)
    runner = Runner(ports, scratch_queue, tmp_path / "queue.toml")
    cfg = Config(budget=8, shares=SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    lock = tmp_path / "warm.lock"
    job = {"ticket": "a", "team": "team-moot", "state": "queued", "kind": "run", "class": "dev",
           "key": "k-a", "command": [], "submitted": 1, "cost": 1, "tool": str(tmp_path / "unused"),
           "record": None, "env": {}, "worktree": str(tmp_path), "warm_lock": str(lock)}
    ports.files.write_atomic(scratch_queue / "a.json", json.dumps(job))
    runner.jobs = {"a": job}
    next_job = runner.next_job

    token = ports.files.lock(lock)

    def next_then_free(cfg, guard):
        picked = next_job(cfg, guard)
        ports.files.unlock(token)
        return picked

    monkeypatch.setattr(runner, "next_job", next_then_free)
    runner.start_jobs(cfg, Guard(0.0, 0.9))

    assert runner.jobs["a"]["state"] == "queued"
    assert runner.children == {}
    log = scratch_queue.parent / "buildq-holds.log"
    assert not ports.files.exists(log) or ports.files.read_text(log) == ""
    assert capsys.readouterr().err == ""
