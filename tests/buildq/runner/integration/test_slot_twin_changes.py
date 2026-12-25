# codechi:test zit
import copy
from pathlib import Path

import pytest

from dan.buildq.slot.client import command
from dan.testing.buildq import child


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
    path, _ = write_job(old, world.q, name, args, binary=str(tool))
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
    path, _ = write_job(old, world.q, name, args, binary=str(tool))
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
