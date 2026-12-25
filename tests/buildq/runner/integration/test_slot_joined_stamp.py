# codechi:test zit
import copy
from pathlib import Path

import pytest

from dan.buildq.slot.client import command
from dan.testing.buildq import child

OWN_NOW, OWN_AFTER, JOIN = "own-now", "own-after", "join"


@pytest.mark.parametrize("scenario,start,outcome", [
    pytest.param("restamp-other-tree", "queued", OWN_NOW, id="joined-queued-then-restamped"),
    pytest.param("restamp-other-tree", "running", OWN_NOW, id="joined-running-before-restamp"),
    pytest.param("stamp-later-same-tree", "queued", JOIN, id="joined-queued-tree-kept-edited"),
    pytest.param("stamp-later-same-tree", "running", JOIN, id="joined-running-tree-kept-edited"),
    pytest.param("restamp-fails", "granted", OWN_NOW, id="restamp-fails-stores-none"),
    pytest.param("store-fails", "granted", OWN_AFTER, id="stamp-store-fails-unjoinable"),
])
def test_command_joins_only_after_owner_stamp(ports, world, monkeypatch, scenario, start, outcome):
    from dan.buildq.slot.admission import write_job
    from dan.buildq.slot.served import Served
    from dan.buildq.slot.tree_fingerprint import tree_fingerprint

    ports.cwd = Path("/work/team-x/project")
    top = str(ports.cwd)
    ports.git.init(top)
    name, args = "cctao", ["check", "--json"]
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
    failing = {"on": False}

    def edit():
        ports.git.working(top).files["new.txt"] = b"changed"
        assert tree_fingerprint(old) != before

    def running(path, **change):
        world.write(path, world.read(path.stem) | {"state": "running", "started": ports.clock.now(), **change})

    if start == "granted":
        resolve, lock = ports.git.resolve, ports.files.lock

        def fail_resolve(*a, **k):
            if failing["on"] and scenario == "restamp-fails":
                raise RuntimeError("git resolve failed")
            return resolve(*a, **k)

        def fail_lock(path, *a, **k):
            if failing["on"] and scenario == "store-fails" and Path(path) == world.q / ".lock":
                raise OSError("queue lock failed")
            return lock(path, *a, **k)

        monkeypatch.setattr(ports.git, "resolve", fail_resolve)
        monkeypatch.setattr(ports.files, "lock", fail_lock)

        def grant():
            path, = world.files.glob(world.q, "*.json")
            running(path)
            failing["on"] = True

        ports.clock.call_later(0.1, grant)
        path = Path(command(old, name, args)[2])
        failing["on"] = False
        if scenario == "restamp-fails":
            assert world.read(path.stem)["fingerprint"] is None
    else:
        path, _ = write_job(old, world.q, name, args, binary=str(tool))
        if start == "running":
            running(path)
            if scenario == "stamp-later-same-tree":
                edit()

    output, error = b'{"findings": []}\n\xff', b"warn\n"
    world.files.write_atomic(path.with_suffix(".out"), b'{"partial":')
    world.files.write_atomic(path.with_suffix(".err"), b"warn\n")
    streams = []
    ports.write_stream = lambda fd, data: streams.append((fd, data))
    ports.report = lambda message: streams.append((2, message.encode() + b"\n"))

    def restamp():
        assert world.read(path.stem)["state"] == start
        edit()
        running(path, fingerprint=tree_fingerprint(old), stamped=True)
        ports.git.working(top).files.pop("new.txt")
        assert tree_fingerprint(ports) == before

    def run_unstamped():
        edit()
        running(path)

    def stamp():
        running(path, fingerprint=tree_fingerprint(old), stamped=True)

    def finish():
        world.files.write_atomic(path.with_suffix(".out"), output)
        world.files.write_atomic(path.with_suffix(".err"), error)
        world.write(path, world.read(path.stem) | {"state": "done", "exit": 1})

    def grant_retry():
        news = [new for new in world.files.glob(world.q, "*.json") if new != path]
        for new in news:
            running(new)
        if not news:
            ports.clock.call_later(0.5, grant_retry)

    if scenario == "restamp-other-tree":
        ports.clock.call_later(0.1, restamp)
    elif scenario == "stamp-later-same-tree":
        if start == "queued":
            ports.clock.call_later(0.1, run_unstamped)
        ports.clock.call_later(1, stamp)
    ports.clock.call_later({OWN_NOW: 30, OWN_AFTER: 0.5, JOIN: 7}[outcome], finish)
    ports.clock.call_later(0.5, grant_retry)
    log = path.with_suffix(".log")
    if outcome == JOIN:
        with pytest.raises(Served) as served:
            command(ports, name, args)
        assert served.value.code == 1
        assert b"".join(data for fd, data in streams if fd == 1) == output
        assert b"".join(data for fd, data in streams if fd == 2) == error
        assert world.files.glob(world.q, "*.json") == [path]
        lines = world.files.read_text(log).splitlines()
        assert len(lines) == 2 and all(path.stem in line for line in lines)
        assert "exit" not in lines[0] and lines[1].endswith("exit 1")
        return
    try:
        argv = command(ports, name, args)
    except Served:
        argv = None
    assert argv is not None
    assert argv[3:] == [str(tool), *args]
    assert len(world.files.glob(world.q, "*.json")) == 2
    assert world.read(Path(argv[2]).stem)["pid"] == ports.pid
    assert world.read(path.stem)["state"] == ("running" if outcome == OWN_NOW else "done")
    assert streams == []
    assert not world.files.exists(log)


@pytest.mark.parametrize("first", [pytest.param("other-tree", id="joins-matching-job-listed-after-other-tree")])
def test_command_joins_the_matching_running_job(ports, world, first):
    from dan.buildq.slot.admission import write_job
    from dan.buildq.slot.served import Served

    ports.cwd = Path("/work/team-x/project")
    top = str(ports.cwd)
    ports.git.init(top)
    name, args = "cctao", ["check", "--json"]
    tool = ports.home / "tools" / name
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, name, mode=0o700)
    ports.env.update(PATH=str(tool.parent), CODETEAM_BUILDQ_TICK="0.1")
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})
    owners = []
    for suffix in ("aaa", "bbb"):
        owner = copy.copy(ports)
        owner.env = ports.env.copy()
        owner.pid = child(ports.proc, 0, 60)
        owner.ticket_suffix = lambda s=suffix: s
        path, _ = write_job(owner, world.q, name, args, binary=str(tool))
        world.write(path, world.read(path.stem) | {"state": "running", "started": ports.clock.now(), "stamped": True})
        owners.append(path)
        ports.git.working(top).files["new.txt"] = b"changed"
    other, matching = owners
    ports.pid = child(ports.proc, 0, 60)
    ports.ticket_suffix = lambda: "new"
    output, error = b'{"findings": []}\n\xff', b"warn\n"
    streams = []
    ports.write_stream = lambda fd, data: streams.append((fd, data))
    ports.report = lambda message: streams.append((2, message.encode() + b"\n"))

    def finish():
        world.files.write_atomic(matching.with_suffix(".out"), output)
        world.files.write_atomic(matching.with_suffix(".err"), error)
        world.write(matching, world.read(matching.stem) | {"state": "done", "exit": 1})

    ports.clock.call_later(1, finish)
    with pytest.raises(Served) as served:
        command(ports, name, args)
    assert served.value.code == 1
    assert b"".join(data for fd, data in streams if fd == 1) == output
    assert b"".join(data for fd, data in streams if fd == 2) == error
    assert sorted(world.files.glob(world.q, "*.json")) == sorted(owners)
    assert world.read(other.stem)["state"] == "running"
