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
from dan.paths.env_name import env_name
from dan.testing.buildq import child


def test_same_build_running_counts_a_pid_it_cannot_signal(ports, tmp_path, monkeypatch):
    ports.cwd = Path("/worktree")
    ports.git.init(str(ports.cwd))
    pid = child(ports.proc, 0, 60)
    job = {"ticket": "a", "kind": "slot", "state": "running", "worktree": "/worktree",
           "command": ["cargo", "check"], "pid": pid, "submitted": ports.clock.now()}
    ports.files.write_atomic(tmp_path / "a.json", json.dumps(job))

    ports.proc.denied.add(pid)
    result = same_build_running(ports, tmp_path, "cargo", ["check"])
    assert result is not None and result["ticket"] == "a"


@pytest.mark.parametrize("name,args,scenario", [
    pytest.param("cctao", ["check", "--json"], "cctao-bytes", id="cctao-queued-bytes"),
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
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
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
    streams = []
    ports.write_stream = lambda fd, data: streams.append((fd, data))
    if scenario == "cctao-bytes" or (name == "cargo" and scenario == "done"):
        ports.report = lambda message: streams.append((2, message.encode() + b"\n"))
    output = b'\xff\xc3\xa9'
    error = b"warn\n"

    def join():
        old_path, = world.files.glob(world.q, "*.json")
        old_row = json.loads(world.files.read_text(old_path))
        assert old_row["state"] == "queued" and old_row["pid"] == old.pid
        assert ports.proc.pid_alive(old.pid)

        def settle():
            assert world.files.glob(world.q, "*.json") == [old_path]
            assert json.loads(world.files.read_text(old_path)) == old_row
            assert not ports.env.get(env_name("CODETEAM_SLOT_HELD"))
            milestones.append("joined")
            if owner_gone:
                ports.proc.signal(old.pid, signal.SIGTERM)
                assert not ports.proc.pid_alive(old.pid)
                milestones.append("owner-gone")
                if scenario == "owner-gone-settled":
                    world.write(old_path, old_row | {"state": "broken", "reason": "submitter gone before start"})
                ports.clock.call_later(0.1, grant_retry)
            else:
                world.write(old_path, old_row | {"state": "running", "started": ports.clock.now(), "stamped": True})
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
            assert not ports.env.get(env_name("CODETEAM_SLOT_HELD"))
            row = json.loads(world.files.read_text(old_path))
            assert row["state"] == "running" and row["pid"] == old.pid
            milestones.append("finished")
            if name in ("cctao", "cargo"):
                world.files.write_atomic(old_path.with_suffix(".out"), output)
                world.files.write_atomic(old_path.with_suffix(".err"), error)
            state, code = ("broken", 3) if scenario == "broken" else ("done", 1 if name == "cctao" else 0 if scenario == "retry" else 7)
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
            assert served.value.code == (3 if scenario == "broken" else 1 if name == "cctao" else 0 if scenario == "retry" else 7)
            if name in ("cctao", "cargo"):
                assert b"".join(data for fd, data in streams if fd == 1) == output
                assert b"".join(data for fd, data in streams if fd == 2) == error
            assert world.files.glob(world.q, "*.json") == [old_path]
            assert json.loads(world.files.read_text(old_path))["state"] == ("broken" if scenario == "broken" else "done")
            assert not ports.env.get(env_name("CODETEAM_SLOT_HELD"))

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


@pytest.mark.parametrize("name,args,joined,change", [
    pytest.param("cctao", ["check", "--json"], True, None, id="cctao-running-shared"),
    pytest.param("cargo", ["build"], False, None, id="cargo-running-reruns"),
    pytest.param("cctao", ["check", "--json"], False, "tree", id="cctao-running-tree-edited"),
    pytest.param("cctao", ["check", "--json"], False, "cwd", id="cctao-running-other-cwd"),
])
def test_command_running_twin(ports, world, name, args, joined, change):
    from dan.buildq.slot.admission import write_job
    from dan.buildq.slot.served import Served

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
    path = write_job(old, world.q, name, args, binary=str(tool))
    world.write(path, world.read(path.stem) | {"state": "running", "started": ports.clock.now(), "stamped": True})
    if change == "tree":
        ports.git.working(str(ports.cwd)).files["new.txt"] = b"changed"
    elif change == "cwd":
        ports.cwd = ports.cwd / "subdir"
    output, error = b'{"findings": []}\n\xff', b"warn\n"
    streams = []
    ports.write_stream = lambda fd, data: streams.append((fd, data))
    ports.report = lambda message: streams.append((2, message.encode() + b"\n"))

    def finish():
        assert world.files.glob(world.q, "*.json") == [path]
        world.files.write_atomic(path.with_suffix(".out"), output)
        world.files.write_atomic(path.with_suffix(".err"), error)
        world.write(path, world.read(path.stem) | {"state": "done", "exit": 1})

    def grant():
        for new in world.files.glob(world.q, "*.json"):
            if new != path:
                world.write(new, world.read(new.stem) | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(30 if name == "cctao" and not joined else 0.1, finish)
    ports.clock.call_later(5.1, grant)
    if joined:
        with pytest.raises(Served) as served:
            command(ports, name, args)
        assert served.value.code == 1
        assert b"".join(data for fd, data in streams if fd == 1) == output
        assert b"".join(data for fd, data in streams if fd == 2) == error
        assert world.files.glob(world.q, "*.json") == [path]
    else:
        argv = command(ports, name, args)
        assert argv[3:] == [str(tool), *args]
        assert len(world.files.glob(world.q, "*.json")) == 2
        if name == "cctao":
            assert world.read(path.stem)["state"] == "running"
            assert streams == []
            assert not world.files.exists(path.with_suffix(".log"))


@pytest.mark.parametrize("name,args", [
    pytest.param("cctao", ["check", "--json"], id="cctao-granted-after-edit-stamped"),
])
def test_command_granted_after_edit(ports, world, name, args):
    from dan.buildq.slot.served import Served
    from dan.buildq.slot.tree_fingerprint import tree_fingerprint

    ports.cwd = Path("/work/team-x/project")
    top = str(ports.cwd)
    ports.git.init(top)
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
    before = tree_fingerprint(old)
    after = []
    streams = []
    ports.write_stream = lambda fd, data: streams.append((fd, data))
    output, error = b'{"findings": []}\n\xff', b"warn\n"

    def edit_and_grant():
        path, = world.files.glob(world.q, "*.json")
        assert world.read(path.stem)["state"] == "queued"
        ports.git.working(top).files["new.txt"] = b"changed"
        after.append(tree_fingerprint(old))
        world.write(path, world.read(path.stem) | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(0.1, edit_and_grant)
    argv = command(old, name, args)
    path = Path(argv[2])
    assert argv[3:] == [str(tool), *args]
    assert after[0] != before

    def finish():
        assert world.files.glob(world.q, "*.json") == [path]
        world.files.write_atomic(path.with_suffix(".out"), output)
        world.files.write_atomic(path.with_suffix(".err"), error)
        world.write(path, world.read(path.stem) | {"state": "done", "exit": 1})

    def grant_retry():
        for new in world.files.glob(world.q, "*.json"):
            if new != path:
                world.write(new, world.read(new.stem) | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(7, finish)
    ports.clock.call_later(10.1, grant_retry)
    with pytest.raises(Served) as served:
        command(ports, name, args)
    assert served.value.code == 1
    assert b"".join(data for fd, data in streams if fd == 1) == output
    assert b"".join(data for fd, data in streams if fd == 2) == error
    assert world.files.glob(world.q, "*.json") == [path]


@pytest.mark.parametrize("name,args,change", [
    pytest.param("cctao", ["check", "--json"], "tree", id="cctao-queued-tree-edited"),
    pytest.param("cargo", ["build"], "cwd", id="cargo-queued-other-cwd"),
])
def test_command_does_not_join_changed_queued_job(ports, world, name, args, change):
    from dan.buildq.slot.admission import write_job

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
    path = write_job(old, world.q, name, args, binary=str(tool))
    if change == "tree":
        ports.git.working(str(ports.cwd)).files["new.txt"] = b"changed"
    else:
        ports.cwd = ports.cwd / "subdir"

    def grant():
        for new in world.files.glob(world.q, "*.json"):
            if new != path:
                world.write(new, world.read(new.stem) | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(0.1, grant)
    argv = command(ports, name, args)
    assert argv[3:] == [str(tool), *args]
    assert len(world.files.glob(world.q, "*.json")) == 2
    assert world.read(path.stem)["state"] == "queued"
    assert world.read(Path(argv[2]).stem)["pid"] == ports.pid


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
