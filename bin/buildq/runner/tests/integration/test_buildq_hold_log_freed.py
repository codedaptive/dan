import fcntl
import json

from dan.model.queue import Config


def test_buildq_hold_log_freed(buildq, scratch_queue, tmp_path, capsys, monkeypatch):
    runner = buildq.Runner(scratch_queue, tmp_path / "queue.toml")
    cfg = Config(budget=8, shares=buildq.SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    lock = tmp_path / "warm.lock"
    job = {"ticket": "a", "team": "team-moot", "state": "queued", "kind": "run", "class": "dev",
           "key": "k-a", "command": [], "submitted": 1, "cost": 1, "tool": str(tmp_path / "unused"),
           "record": None, "env": {}, "worktree": str(tmp_path), "warm_lock": str(lock)}
    (scratch_queue / "a.json").write_text(json.dumps(job))
    runner.jobs = {"a": job}
    next_job = runner.next_job

    with lock.open("w") as fd:
        fcntl.flock(fd, fcntl.LOCK_EX)

        def next_then_free(cfg, guard):
            picked = next_job(cfg, guard)
            fcntl.flock(fd, fcntl.LOCK_UN)
            fd.close()
            return picked

        monkeypatch.setattr(runner, "next_job", next_then_free)
        runner.start_jobs(cfg, buildq.Guard(0.0, 0.9))

    assert runner.jobs["a"]["state"] == "queued"
    assert runner.children == {}
    log = scratch_queue.parent / "buildq-holds.log"
    assert not log.exists() or log.read_text() == ""
    assert capsys.readouterr().err == ""
