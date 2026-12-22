# codechi:test zit
import copy
import json
import signal
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

import pytest

from dan.buildq.slot.admission import same_build_running
from dan.buildq.slot.client import command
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
    pytest.param("cargo", ["build"], "owner-gone", id="dead-owner-no-runner"),
])
def test_command_joins_queued_job(ports, world, name, args, scenario):
    from dan.buildq.slot.served import Served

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
            assert row["binary"] == str(tool)
            milestones.append("retry-granted")
            world.write(new_path, row | {"state": "running"})

        ports.clock.call_later(0.1, settle)
        if owner_gone:
            submitted.append(command(ports, name, args))
        else:
            with pytest.raises(Served) as served:
                command(ports, name, args)
            assert served.value.code == (3 if scenario == "broken" else 0 if scenario == "retry" else 7)
            assert world.files.glob(world.q, "*.json") == [old_path]
            assert json.loads(world.files.read_text(old_path))["state"] == ("broken" if scenario == "broken" else "done")
            assert not ports.env.get("CODETEAM_SLOT_HELD")

    ports.clock.call_later(0.1, join)
    with suppress(QueueUnavailable):
        command(old, name, args)
    assert milestones == (["joined", "owner-gone", "retry-granted"] if owner_gone else
                          ["joined", "requeued", "resumed", "finished"] if scenario == "retry" else
                          ["joined", "finished"])
    if owner_gone:
        assert len(submitted) == 1
        assert submitted[0][3:] == [str(tool), *args]
        row = json.loads(world.files.read_text(Path(submitted[0][2])))
        assert row["binary"] == str(tool) and row["pid"] == ports.pid and row["state"] == "running"
    assert not any(p.invocation.argv[0] == str(tool) for p in ports.proc.processes.values())


@pytest.mark.parametrize("code,expected", [pytest.param(-15, -15, id="sigterm")])
def test_served_exit_like_tool(code, expected):
    root = Path(__file__).resolve().parents[4]
    script = "\n".join([
        "import sys",
        "from pathlib import Path",
        "root = Path(sys.argv[1])",
        "sys.path[:0] = [str(root / 'bin'), str(root / 'lib')]",
        "from buildq.slot.wiring import LocalSlot, exit_like_tool",
        "from dan.buildq.slot.served import Served",
        "exit_like_tool(LocalSlot(root), Served(int(sys.argv[2])).code)",
    ])
    result = subprocess.run([sys.executable, "-c", script, str(root), str(code)], check=False)
    assert result.returncode == expected
