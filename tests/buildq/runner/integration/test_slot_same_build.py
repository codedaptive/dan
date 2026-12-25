# codechi:test zit
import copy
import json
import signal
from contextlib import suppress
from pathlib import Path

import pytest

from dan.buildq.slot.admission import same_build_running
from dan.buildq.slot.client import command
from dan.buildq.slot.slot_always import SlotAlways
from dan.model.errors import QueueUnavailable
from dan.testing.buildq import child


def test_same_build_running_counts_a_pid_it_cannot_signal(ports, tmp_path, monkeypatch):
    ports.cwd = Path("/worktree")
    ports.git.init(str(ports.cwd))
    pid = child(ports.proc, 0, 60)
    # Not this process's pid, which same_build_running skips.
    job = {"ticket": "a", "kind": "slot", "state": "running", "worktree": "/worktree",
           "command": ["cargo", "check"], "pid": pid}
    ports.files.write_atomic(tmp_path / "a.json", json.dumps(job))

    ports.proc.denied.add(pid)
    result = same_build_running(ports, tmp_path, "cargo", ["check"])
    assert result is not None and result["ticket"] == "a"


@pytest.mark.parametrize("name,args,scenario", [
    pytest.param("cargo", ["build"], "done", id="cargo-joined"),
    pytest.param("ccjin", ["prove"], "done", id="ccjin-joined"),
    pytest.param("cargo", ["build"], "owner-gone-settled", id="cargo-owner-gone"),
    pytest.param("ccjin", ["prove"], "retry", id="ccjin-retry"),
    pytest.param("cargo", ["build"], "broken", id="started-broken"),
    pytest.param("cargo", ["build"], "owner-gone", id="dead-owner-unsettled"),
    pytest.param("cargo", ["build"], "always", id="always-queued-not-joined"),
    pytest.param("cargo", ["build"], "always-running", id="always-running-not-joined"),
])
def test_command_joins_queued_job(ports, world, name, args, scenario):
    owner_gone = scenario in ("owner-gone", "owner-gone-settled")

    ports.cwd = Path("/work/team-x/project")
    ports.git.init(str(ports.cwd))
    tool = ports.home / "tools" / name
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, name, mode=0o700)
    ports.env.update(PATH=str(tool.parent), CODETEAM_BUILDQ_TICK="0.1")
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})
    old = copy.copy(ports)
    old.env = ports.env.copy()
    old.pid = child(ports.proc, 0, 60)
    old.ticket_suffix = lambda: "old"
    ports.pid = child(ports.proc, 0, 60)
    ports.ticket_suffix = lambda: "new"
    submitted = []
    milestones = []

    def join():
        old_path, = world.files.glob(world.q, "*.json")
        old_row = json.loads(world.files.read_text(old_path))
        assert old_row["state"] == "queued" and old_row["pid"] == old.pid
        assert ports.proc.pid_alive(old.pid)
        if scenario in ("always", "always-running"):
            original_state = "running" if scenario == "always-running" else "queued"
            world.write(old_path, old_row | {SlotAlways.JOB_FLAG: True, "state": original_state})
            def grant_ordinary():
                other, = [p for p in world.files.glob(world.q, "*.json") if p != old_path]
                row = world.read(other.stem)
                world.write(other, row | {"state": "running", "started": ports.clock.now()})
            ports.clock.call_later(0.1, grant_ordinary)
            submitted.append(command(ports, name, args))
            assert world.read(old_path.stem)["state"] == original_state
            world.write(old_path, old_row | {SlotAlways.JOB_FLAG: True, "state": "running"})
            milestones.append("not-joined")
            return

        def settle():
            assert world.files.glob(world.q, "*.json") == [old_path]
            assert json.loads(world.files.read_text(old_path)) == old_row
            assert not ports.env.get("CODETEAM_SLOT_HELD")
            milestones.append("joined")
            if owner_gone:
                ports.proc.signal(old.pid, signal.SIGTERM)
                assert not ports.proc.pid_alive(old.pid)
                milestones.append("owner-gone")
                if scenario == "owner-gone-settled":
                    world.write(old_path, old_row | {"state": "broken", "reason": "submitter gone before start"})
                ports.clock.call_later(0.1, grant_retry)
            else:
                world.write(old_path, old_row | {"state": "running", "started": ports.clock.now()})
                ports.clock.call_later(0.1, requeue if scenario == "retry" else finish)

        def requeue():
            row = json.loads(world.files.read_text(old_path))
            assert row["state"] == "running"
            assert world.files.glob(world.q, "*.json") == [old_path]
            milestones.append("requeued")
            world.write(old_path, row | {"state": "queued", "front": True, "ting_wait": True, "started": None})
            ports.clock.call_later(0.1, resume)

        def resume():
            row = json.loads(world.files.read_text(old_path))
            assert row["state"] == "queued" and row["front"] and row["ting_wait"]
            assert world.files.glob(world.q, "*.json") == [old_path]
            milestones.append("resumed")
            world.write(old_path, row | {"state": "running", "ting_wait": False, "started": ports.clock.now()})
            ports.clock.call_later(0.1, finish)

        def finish():
            assert world.files.glob(world.q, "*.json") == [old_path]
            assert not ports.env.get("CODETEAM_SLOT_HELD")
            row = json.loads(world.files.read_text(old_path))
            assert row["state"] == "running" and row["pid"] == old.pid
            milestones.append("finished")
            state, code = ("broken", 3) if scenario == "broken" else ("done", 0 if scenario == "retry" else 7)
            world.write(old_path, row | {"state": state, "exit": code})

        def grant_retry():
            paths = world.files.glob(world.q, "*.json")
            new_paths = [path for path in paths if path != old_path]
            if not new_paths:
                if scenario == "owner-gone":
                    raise QueueUnavailable("dead owner was not released")
                ports.clock.call_later(0.1, grant_retry)
                return
            new_path, = new_paths
            row = json.loads(world.files.read_text(new_path))
            assert len(paths) == 2 and row["state"] == "queued" and row["pid"] == ports.pid
            assert row.get("binary") == str(tool)
            milestones.append("retry-granted")
            world.write(new_path, row | {"state": "running"})

        ports.clock.call_later(0.1, settle)
        if owner_gone:
            submitted.append(command(ports, name, args))
        else:
            with pytest.raises(Exception) as served:
                command(ports, name, args)
            assert type(served.value).__name__ == "Served"
            assert served.value.code == (3 if scenario == "broken" else 0 if scenario == "retry" else 7)
            assert world.files.glob(world.q, "*.json") == [old_path]
            assert json.loads(world.files.read_text(old_path))["state"] == ("broken" if scenario == "broken" else "done")
            assert not ports.env.get("CODETEAM_SLOT_HELD")

    ports.clock.call_later(0.1, join)
    with suppress(QueueUnavailable):
        command(old, name, args)
    assert milestones == (["not-joined"] if scenario in ("always", "always-running") else
                          ["joined", "owner-gone", "retry-granted"] if owner_gone else
                          ["joined", "requeued", "resumed", "finished"] if scenario == "retry" else
                          ["joined", "finished"])
    if owner_gone or scenario in ("always", "always-running"):
        assert len(submitted) == 1
        assert submitted[0][3:] == [str(tool), *args]
        row = json.loads(world.files.read_text(Path(submitted[0][2])))
        assert row.get("binary") == str(tool) and row["pid"] == ports.pid and row["state"] == "running"
    assert not any(p.invocation.argv[0] == str(tool) for p in ports.proc.processes.values())


