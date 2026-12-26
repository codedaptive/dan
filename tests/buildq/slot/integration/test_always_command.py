# codechi:test zit
import json
from pathlib import Path

import pytest
from dan.buildq.slot.client import command
from dan.paths.env_name import env_name


@pytest.mark.parametrize("marker,owner,state,inherits,queue_key,local,with_record", [
    pytest.param("CODETEAM_SLOT_TICKET", "same", "running", True, None, False, False, id="same-process"),
    pytest.param("CODETEAM_SLOT_TICKET", "ancestor", "running", True, None, False, False, id="codeteam-slot-ticket-ancestor"),
    pytest.param("CODETEAM_BUILDQ_TICKET", "ancestor", "running", True, None, False, False, id="codeteam-buildq-ticket-ancestor"),
    pytest.param("CODETEAM_SLOT_TICKET", "ancestor", "done", False, None, False, False, id="stale-ticket"),
    pytest.param("CODETEAM_SLOT_TICKET", "unrelated", "running", False, None, False, False, id="unrelated-pid"),
    pytest.param("CODETEAM_SLOT_TICKET", "dead", "running", False, None, False, False, id="dead-pid"),
    pytest.param("CODETEAM_SLOT_TICKET", "reused", "running", False, None, False, False, id="reused-pid"),
    pytest.param("CODETEAM_SLOT_TICKET", "self-reused", "running", False, None, False, False, id="self-pid-reused"),
    pytest.param("CODETEAM_SLOT_TICKET", "no-pid", "running", False, None, False, False, id="no-pid"),
    pytest.param("CODETEAM_SLOT_HELD", None, None, False, None, False, False, id="held-flag-alone"),
    pytest.param("CODETEAM_SLOT_TICKET", None, None, False, None, False, False, id="missing-ticket"),
    pytest.param(None, None, None, False, "CODETEAM_QUEUE_DIR", False, False, id="codeteam-queue-dir"),
    pytest.param(None, None, None, False, None, True, False, id="local-bin-only"),
    pytest.param(None, None, None, False, None, False, True, id="granted-record"),
    pytest.param("CODETEAM_SLOT_TICKET", "held-prove", "running", True, None, False, False,
                 id="held-prove-without-record"),
    pytest.param("CODETEAM_SLOT_TICKET", "held-prove", "running", True, None, False, True,
                 id="held-prove-with-record"),
    pytest.param("CODETEAM_SLOT_TICKET", "held-plan", "running", True, None, False, False,
                 id="held-plan-without-record"),
    pytest.param("CODETEAM_SLOT_TICKET", "held-plan", "running", True, None, False, True,
                 id="held-plan-with-record"),
    pytest.param("CODETEAM_SLOT_TICKET", "held-help", "running", True, None, False, False,
                 id="held-help-without-record"),
    pytest.param("CODETEAM_SLOT_TICKET", "held-help", "running", True, None, False, True,
                 id="held-help-with-record"),
])
def test_always_command(ports, world, tmp_path, marker, owner, state, inherits, queue_key, local, with_record):
    from dan.buildq.slot.always_command import always_command
    from dan.testing.buildq import child, held_slot

    if owner in ("held-prove", "held-plan", "held-help"):
        tool = tmp_path / "tools" / "ccjin"
        ports.files.ensure_folder(tool.parent)
        ports.files.write_atomic(tool, "tool", mode=0o755)
        ports.env["PATH"] = str(tool.parent)
        held_slot(ports, world.q, ticket="ticket-1")
        record = str(tmp_path / "record.json") if with_record else None
        args = {"held-prove": ["prove", "--level", "zut"], "held-plan": ["prove", "--plan"],
                "held-help": ["prove", "--help"]}[owner]
        prefix = []
        if with_record:
            prefix = [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), "--held", "ticket-1", record]
            if owner == "held-prove":
                prefix.append("--repeat")
        elif owner == "held-prove":
            prefix = [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), "--held-prove"]
        assert always_command(ports, None, ["ccjin", *args], record=record) == [*prefix, str(tool), *args]
        return

    tool = (ports.home / ".local" / "bin" if local else tmp_path / "tools") / "custom-tool"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "tool", mode=0o755)
    ports.git.init(str(ports.cwd))
    alternate = tmp_path / "alternate-queue"
    queue = alternate if queue_key == "CODETEAM_QUEUE_DIR" else world.q
    ports.files.ensure_folder(queue)
    ports.env.update({"PATH": str(tmp_path / "empty") if local else str(tool.parent),
                      env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
    if queue_key:
        ports.env[env_name(queue_key)] = str(alternate)
    else:
        ports.env[env_name("CODETEAM_QUEUE_DIR")] = str(queue)
    if marker:
        ports.env[env_name(marker)] = "1" if marker == "CODETEAM_SLOT_HELD" else "ticket-1"
    ports.pid = child(ports.proc, 0, 60)
    pid = ports.pid if owner in ("same", "self-reused") else child(ports.proc, 0, 0 if owner == "dead" else 60)
    if state:
        submitted = ports.clock.now() - (10 if owner in ("reused", "self-reused") else 0)
        if owner in ("reused", "self-reused"):
            assert ports.proc.pid_alive(pid) and not ports.proc.pid_alive(pid, started=submitted)
        if owner == "same":
            assert ports.proc.pid_alive(pid, started=submitted)
        if owner == "dead":
            assert not ports.proc.pid_alive(pid)
        job = {"state": state, "kind": "slot", "submitted": submitted}
        if owner != "no-pid":
            job["pid"] = pid
        world.write(queue / "ticket-1.json", job)
    middle = child(ports.proc, 0, 60)
    ports.proc.processes[ports.pid].parent = middle
    ports.proc.processes[middle].parent = 1 if owner == "unrelated" or pid == ports.pid else pid
    world.files.lock(queue / ".runner.lock")
    world.write(queue.parent / "queue-runner.json", {"beat": ports.clock.now()})

    def grant():
        for path in world.files.glob(queue, "*.json"):
            row = json.loads(world.files.read_text(path))
            if row["state"] == "queued":
                world.write(path, row | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(.1, grant)
    record = str(tmp_path / "record.json") if with_record else None
    argv = always_command(ports, None, ["custom-tool", "--help"], record=record)
    jobs = [path for path in world.files.glob(queue, "*.json") if path.stem != "ticket-1"]
    assert len(jobs) == (0 if inherits else 1)
    if inherits:
        assert argv == [str(tool), "--help"]
        return
    path, = jobs
    flags = ["--record", record] if with_record else []
    assert argv == [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), str(path), *flags, str(tool), "--help"]
    row = json.loads(world.files.read_text(path))
    assert row["always"] is True
    assert row["class"] == "dev"
    assert row["command"] == ["custom-tool", "--help"]
    assert row["state"] == "running"
    assert ports.env[env_name("CODETEAM_SLOT_HELD")] == "1"
    assert ports.env[env_name("CODETEAM_SLOT_TICKET")] == path.stem
    if queue_key:
        other = world.q if queue_key == "CODETEAM_QUEUE_DIR" else alternate
        assert not world.files.glob(other, "*.json")


@pytest.mark.parametrize("position", [pytest.param(3, id="queue-full-then-granted")])
def test_always_command_queued_then_granted(ports, world, tmp_path, capsys, position):
    from dan.buildq.slot.always_command import always_command

    tool = tmp_path / "tools" / "custom-tool"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "tool", mode=0o755)
    ports.git.init(str(ports.cwd))
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_QUEUE_DIR"): str(world.q),
                      env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})

    def queue_full():
        path, = world.files.glob(world.q, "*.json")
        world.write(path, world.read(path.stem) | {"position": position})

    def grant():
        path, = world.files.glob(world.q, "*.json")
        row = world.read(path.stem)
        assert row["position"] == 3
        world.write(path, row | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(.1, queue_full)
    ports.clock.call_later(.3, grant)
    argv = always_command(ports, None, ["custom-tool", "arg"])
    path, = world.files.glob(world.q, "*.json")
    assert argv == [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), str(path), str(tool), "arg"]
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("marked", [
    pytest.param(True, id="existing-marked-job"),
    pytest.param(False, id="existing-unmarked-job"),
])
def test_always_command_with_queued_twin(ports, world, tmp_path, marked):
    from dan.buildq.slot.always_command import always_command
    from dan.testing.buildq import child

    tool = tmp_path / "tools" / "custom-tool"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "tool", mode=0o755)
    ports.git.init(str(ports.cwd))
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_QUEUE_DIR"): str(world.q),
                      env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
    pid = child(ports.proc, 0, 60)
    first = world.put("first", state="queued", kind="slot", pid=pid, worktree=str(ports.cwd),
                      command=["custom-tool", "arg"], tool="custom-tool", always=marked)
    assert ports.proc.pid_alive(pid) and pid != ports.pid
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})

    def grant():
        for path in world.files.glob(world.q, "*.json"):
            if path.stem != "first":
                world.write(path, world.read(path.stem) | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(.1, grant)
    ports.clock.call_later(1, lambda: pytest.fail("always command joined the queued job"))
    argv = always_command(ports, None, ["custom-tool", "arg"])
    jobs = world.files.glob(world.q, "*.json")
    assert len(jobs) == 2
    path = Path(argv[2])
    assert path in jobs and path.stem != "first"
    assert argv == [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), str(path), str(tool), "arg"]
    assert world.read("first") == first
    assert world.read(path.stem)["always"] is True
    assert world.read(path.stem)["state"] == "running"


@pytest.mark.parametrize("marked", [
    pytest.param(True, id="gated-skips-marked"),
    pytest.param(False, id="gated-twins-unmarked"),
])
def test_gated_command_with_queued_twin(ports, world, tmp_path, marked):
    from dan.buildq.slot.served import Served
    from dan.testing.buildq import child

    tool = tmp_path / "tools" / "cargo"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "tool", mode=0o755)
    ports.git.init(str(ports.cwd))
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_QUEUE_DIR"): str(world.q),
                      env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
    pid = child(ports.proc, 0, 60)
    first = world.put("first", state="queued", kind="slot", pid=pid, worktree=str(ports.cwd), cwd=str(ports.cwd),
                      command=["cargo", "build"], tool="cargo", **({"always": True} if marked else {}))
    assert ports.proc.pid_alive(pid) and pid != ports.pid
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})

    def finish_or_grant():
        if not marked:
            world.write(world.q / "first.json", first | {"state": "done", "exit": 0})
        else:
            for path in world.files.glob(world.q, "*.json"):
                if path.stem != "first":
                    world.write(path, world.read(path.stem) | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(.1, finish_or_grant)
    ports.clock.call_later(1, lambda: pytest.fail("gated command did not complete"))
    if not marked:
        with pytest.raises(Served) as served:
            command(ports, "cargo", ["build"])
        assert served.value.code == 0
        assert len(world.files.glob(world.q, "*.json")) == 1
        assert world.read("first")["state"] == "done"
        return
    argv = command(ports, "cargo", ["build"])
    jobs = world.files.glob(world.q, "*.json")
    assert len(jobs) == 2
    path = Path(argv[2])
    assert path in jobs and path.stem != "first"
    assert argv == [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), str(path), str(tool), "build"]
    assert world.read("first") == first
    assert world.read(path.stem)["state"] == "running"


@pytest.mark.parametrize("args", [pytest.param(["custom-tool", "arg"], id="two-always-queued")])
def test_always_command_two_queued(ports, world, tmp_path, args):
    import copy

    from dan.buildq.slot.always_command import always_command
    from dan.testing.buildq import child

    tool = tmp_path / "tools" / "custom-tool"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "tool", mode=0o755)
    ports.git.init(str(ports.cwd))
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_QUEUE_DIR"): str(world.q),
                      env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
    ports.pid = child(ports.proc, 0, 60)
    suffixes = iter(("abc123", "def456"))
    ports.ticket_suffix = lambda: next(suffixes)
    second = copy.copy(ports)
    second.env = ports.env.copy()
    second.pid = child(ports.proc, 0, 60)
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})
    commands = []

    def grant():
        paths = world.files.glob(world.q, "*.json")
        assert len(paths) == 2
        for path in paths:
            row = world.read(path.stem)
            assert row["state"] == "queued" and row["always"] is True
            world.write(path, row | {"state": "running", "started": ports.clock.now()})

    def submit_second():
        path, = world.files.glob(world.q, "*.json")
        row = world.read(path.stem)
        assert row["state"] == "queued" and ports.proc.pid_alive(row["pid"])
        assert row["pid"] != second.pid
        ports.clock.call_later(.1, grant)
        commands.append(always_command(second, None, args))

    ports.clock.call_later(.1, submit_second)
    ports.clock.call_later(1, lambda: pytest.fail("always commands did not get separate tickets"))
    commands.append(always_command(ports, None, args))
    assert len({argv[2] for argv in commands}) == 2
    for argv in commands:
        path = Path(argv[2])
        assert argv == [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), str(path), str(tool), "arg"]
        assert world.read(path.stem)["always"] is True
