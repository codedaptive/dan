# codechi:test zit
from pathlib import Path

import pytest
from dan.buildq.slot.client import command


@pytest.mark.parametrize(
    "marker,value",
    [("CODETEAM_SLOT_HELD", "1"), ("CODETEAM_BUILDQ_TICKET", "ticket-1")],
)
@pytest.mark.parametrize(
    "tool,calls,expected",
    [
        ("cargo", [["build"], ["test"]], ["build", "test"]),
        ("swift", [["build", "-j", "2"], ["test", "-j", "2"]],
         ["build -j 2", "test -j 2"]),
        ("xcodebuild", [["-scheme", "S", "build", "-jobs", "2"],
                        ["-scheme", "S", "test", "-jobs", "2"]],
         ["-scheme S build -jobs 2", "-scheme S test -jobs 2"]),
    ],
    ids=["cargo", "swift", "xcodebuild"],
)
def test_nested_builds_use_parent_slot(ports, tmp_path, marker, value, tool, calls, expected):
    stub = tmp_path / "stub"
    ports.files.ensure_folder(stub)
    fake = stub / tool
    ports.files.write_atomic(fake, tool, mode=0o755)
    queue = tmp_path / "queue"
    ports.files.ensure_folder(queue)
    ports.env.update({"PATH": str(stub), "CODETEAM_QUEUE_DIR": str(queue), marker: value})
    commands = [command(ports, tool, args) for args in calls]
    assert [" ".join(argv[argv.index(str(fake)) + 1:]) for argv in commands] == expected
    assert ports.files.glob(queue, "*.json") == []
    if tool == "xcodebuild":
        assert len(commands) == 2
        assert all(argv[:2] == [ports.python, str(ports.root / "bin/buildq/slot/xcodebuild_watch.py")] for argv in commands)
    else:
        assert all(argv[0] == str(fake) for argv in commands)


@pytest.mark.parametrize("marker,pid,kind,waits", [
    pytest.param("CODETEAM_BUILDQ_TICKET", 4242, "run", False, id="runner-ticket-same-process"),
    pytest.param("CODETEAM_BUILDQ_TICKET", 500, "run", False, id="runner-ticket-grandchild"),
    pytest.param("CODETEAM_SLOT_TICKET", 500, "slot", False, id="slot-ticket-grandchild"),
    pytest.param("CODETEAM_BUILDQ_TICKET", 800, "run", True, id="unrelated-pid-waits"),
])
def test_ccjin_uses_held_ticket(ports, world, marker, pid, kind, waits):
    from dan.model.process import Result

    ticket = "ticket-1"
    job = dict(state="running", kind=kind, pid=pid)
    if kind == "run":
        job["jin2"] = True
    world.write(world.q / f"{ticket}.json", job)
    ports.env.update({"ZONE_CCJIN": "/tools/ccjin", "CODETEAM_QUEUE_DIR": str(world.q), marker: ticket})
    ports.proc.programs["ps"] = lambda call: (0, Result(0, f"{ports.pid} 700\n700 500\n500 1\n800 1\n1 0\n".encode()))
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})

    def grant():
        for path in world.files.glob(world.q, "*.json"):
            row = world.read(path.stem)
            if row["state"] == "queued":
                world.write(path, row | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(.1, grant)
    args = ["prove", "--level", "zut"]
    argv = command(ports, "ccjin", args)
    new_jobs = [path for path in world.files.glob(world.q, "*.json") if path.stem != ticket]
    assert len(new_jobs) == int(waits)
    if waits:
        assert argv == [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), str(new_jobs[0]), "/tools/ccjin", *args]
    else:
        assert argv == ["/tools/ccjin", *args]


def test_parallel_clippy_tickets_nested_check_held(ports, world, tmp_path):
    stub = tmp_path / "stub"
    ports.files.ensure_folder(stub)
    cargo = str(stub / "cargo")
    ports.files.write_atomic(Path(cargo), "cargo", mode=0o755)
    ports.env.update({"PATH": str(stub), "CODETEAM_QUEUE_DIR": str(world.q), "CODETEAM_BUILDQ_TICK": "0.1"})
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})
    start = dict(ports.env)

    def grant():
        for path in world.files.glob(world.q, "*.json"):
            row = world.read(path.stem)
            if row["state"] == "queued":
                world.write(path, row | {"state": "running", "started": ports.clock.now()})

    held = {}
    for pid, folder in [(501, "/work/team-x/a"), (502, "/work/team-x/b")]:
        ports.env, ports.pid, ports.cwd = dict(start), pid, Path(folder)
        ports.git.init(folder)
        ports.ticket_suffix = lambda pid=pid: f"p{pid}"
        ports.clock.call_later(.1, grant)
        assert command(ports, "cargo", ["clippy"])[3:] == [cargo, "clippy"]
        held[pid] = dict(ports.env)
    rows = sorted((r["pid"], r["command"], r["state"]) for r in map(world.read, (p.stem for p in world.files.glob(world.q, "*.json"))))
    assert rows == [(501, ["cargo", "clippy"], "running"), (502, ["cargo", "clippy"], "running")]
    for pid, env in held.items():
        ports.env, ports.pid = dict(env), pid
        assert command(ports, "cargo", ["check"]) == [cargo, "check"]
        assert ports.env["CARGO_BUILD_JOBS"] == "4"
    assert len(world.files.glob(world.q, "*.json")) == 2


def test_ccjin_plan_estimate_is_stored(ports, world):
    from dan.model.process import Result

    ports.git.init(str(ports.cwd))
    ports.files.write_text(Path(ports.cwd) / "jin.toml", 'levels = ["zut"]\n')
    ports.env.update({"ZONE_CCJIN": "/tools/ccjin", "CODETEAM_QUEUE_DIR": str(world.q)})
    ports.proc.programs["/tools/ccjin"] = lambda call: (
        0, Result(0, b"size: this proof would run 3 tests, about 45 s by their stored durations."))
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})

    def grant():
        for path in world.files.glob(world.q, "*.json"):
            row = world.read(path.stem)
            if row["state"] == "queued":
                world.write(path, row | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(.1, grant)
    command(ports, "ccjin", ["prove", "--level", "zut"])
    path, = world.files.glob(world.q, "*.json")
    assert world.read(path.stem)["jin_estimate_min"] == 0.75


def test_ccjin_prove_of_undeclared_level_runs_ungated(ports, tmp_path):
    ports.git.init(str(ports.cwd))
    ports.files.write_text(Path(ports.cwd) / "jin.toml", 'levels = ["zut", "zit", "rit"]\n')
    queue = tmp_path / "queue"
    ports.files.ensure_folder(queue)
    ports.env.update({"ZONE_CCJIN": "/tools/ccjin", "CODETEAM_QUEUE_DIR": str(queue)})
    argv = command(ports, "ccjin", ["prove", "--level", "bogus"])
    assert argv == ["/tools/ccjin", "prove", "--level", "bogus"]
    assert ports.files.glob(queue, "*.json") == []
