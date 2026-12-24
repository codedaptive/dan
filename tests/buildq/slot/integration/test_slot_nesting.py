# codechi:test zit
from pathlib import Path

import pytest
from dan.buildq.slot.client import command


@pytest.mark.parametrize(
    "marker,value",
    [("CODETEAM_SLOT_HELD", "1"), ("CODETEAM_BUILDQ_TICKET", "ticket-1")],
)
@pytest.mark.parametrize(
    "tool,calls,expected,jobs,expected_jobs",
    [
        pytest.param("cargo", [["build"], ["test"]], ["build", "test"], None, None, id="cargo"),
        pytest.param("swift", [["build", "-j", "2"], ["test", "-j", "2"]],
                     ["build -j 2", "test -j 2"], None, None, id="swift"),
        pytest.param("xcodebuild", [["-scheme", "S", "build", "-jobs", "2"],
                                   ["-scheme", "S", "test", "-jobs", "2"]],
                     ["-scheme S build -jobs 2", "-scheme S test -jobs 2"], None, None, id="xcodebuild"),
        pytest.param("cargo", [["clippy"]], ["clippy"], None, "4", id="clippy-default"),
        pytest.param("cargo", [["check"]], ["check"], "3", "3", id="check-configured"),
    ],
)
def test_nested_builds_use_parent_slot(ports, tmp_path, marker, value, tool, calls, expected, jobs, expected_jobs):
    stub = tmp_path / "stub"
    ports.files.ensure_folder(stub)
    fake = stub / tool
    ports.files.write_atomic(fake, tool, mode=0o755)
    queue = tmp_path / "queue"
    ports.files.ensure_folder(queue)
    ports.env.update({"PATH": str(stub), "CODETEAM_QUEUE_DIR": str(queue), marker: value,
                      "CODETEAM_SLOT_TICKET": "parent"})
    if jobs:
        ports.env["CODETEAM_JOBS_PER_SLOT"] = jobs
    commands = [command(ports, tool, args) for args in calls]
    assert [" ".join(argv[argv.index(str(fake)) + 1:]) for argv in commands] == expected
    assert ports.files.glob(queue, "*.json") == []
    if tool == "xcodebuild":
        assert len(commands) == 2
        assert all(argv[:2] == [ports.python, str(ports.root / "bin/buildq/slot/xcodebuild_watch.py")] for argv in commands)
    else:
        assert all(argv[0] == str(fake) for argv in commands)
    if expected_jobs:
        assert ports.env["CARGO_BUILD_JOBS"] == expected_jobs
        assert ports.env["RUST_TEST_THREADS"] == expected_jobs
        assert ports.env["CODETEAM_SLOT_TICKET"] == "parent"


@pytest.mark.parametrize("args,held", [
    pytest.param(["--version"], False, id="cctao-version"),
    pytest.param(["check", "--help"], False, id="cctao-check-help"),
    pytest.param(["check", "--json"], True, id="cctao-check-held"),
])
def test_cctao_runs_without_turn(ports, tmp_path, args, held):
    tool = tmp_path / "tools/cctao"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "cctao", mode=0o755)
    queue = tmp_path / "queue"
    ports.files.ensure_folder(queue)
    ports.env.update(PATH=str(tool.parent), CODETEAM_QUEUE_DIR=str(queue))
    if held:
        ports.env["CODETEAM_SLOT_HELD"] = "1"
    assert command(ports, "cctao", args) == [str(tool), *args]
    assert ports.files.glob(queue, "*.json") == []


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


@pytest.mark.parametrize("budget,third", [
    pytest.param(2, "queued", id="budget-full-third-waits"),
    pytest.param(3, "running", id="budget-room-third-starts"),
])
def test_parallel_cctao_checks_take_own_tickets(ports, world, runner, tmp_path, budget, third):
    from dan.buildq.runner.constants import SHARES
    from dan.buildq.runner.guard import Guard
    from dan.model.queue import Config

    stub = tmp_path / "stub"
    ports.files.ensure_folder(stub)
    cctao = str(stub / "cctao")
    ports.files.write_atomic(Path(cctao), "cctao", mode=0o755)
    ports.env.update({"PATH": str(stub), "CODETEAM_QUEUE_DIR": str(world.q), "CODETEAM_BUILDQ_TICK": "0.1"})
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})
    start = dict(ports.env)
    cfg = Config(budget=budget, shares=SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    guard = Guard(swap=0.0, swap_max=0.9)

    def decide():
        runner.jobs = {row["ticket"]: row for row in runner.queue.all()}
        runner.price_queued(cfg)
        runner.start_jobs(cfg, guard)

    for pid, folder in [(601, "/work/team-x/a"), (602, "/work/team-x/b")]:
        ports.env, ports.pid, ports.cwd = dict(start), pid, Path(folder)
        ports.git.init(folder)
        ports.ticket_suffix = lambda pid=pid: f"p{pid}"
        ports.clock.call_later(.1, decide)
        assert command(ports, "cctao", ["check"])[3:] == [cctao, "check"]
        assert ports.env["CODETEAM_SLOT_TICKET"]
    rows = [world.read(p.stem) for p in world.files.glob(world.q, "*.json")]
    assert sorted((r["pid"], r["command"], r["state"], r["cost"]) for r in rows) == [
        (601, ["cctao", "check"], "running", 1), (602, ["cctao", "check"], "running", 1)]
    assert len({r["ticket"] for r in rows}) == 2
    world.put("check-c", kind="slot", tool="cctao", command=["cctao", "check"], team=rows[0]["team"],
              worktree="/work/team-x/c")
    decide()
    assert world.read("check-c")["state"] == third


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


@pytest.mark.parametrize("args,mode", [
    pytest.param(["prove"], "plain", id="prove"),
    pytest.param(["prove"], "held", id="prove-held"),
    pytest.param(["prove"], "inherited", id="prove-inherited"),
    pytest.param(["tests-for", "lib/x.py"], "plain", id="tests-for"),
])
def test_command_jin_off_refusal(ports, world, capsys, args, mode):
    from dan.buildq.slot.served import Served
    from dan.model.process import Result

    root = ports.home / "team"
    ports.cwd = root / "checkout"
    ports.git.init(str(ports.cwd))
    manifest = ports.home / "example.toml"
    ports.files.write_text(manifest, f'worktree_root = "{root}"\n[land]\njin = 0\n')
    ports.env.update(CODETEAM_MANIFEST=str(manifest), CODETEAM_QUEUE_DIR=str(world.q), PATH="")
    if mode == "held":
        ports.env["CODETEAM_SLOT_HELD"] = "1"
    if mode == "inherited":
        world.write(world.q / "ticket-1.json", dict(state="running", kind="run", pid=500, jin2=True))
        ports.env["CODETEAM_BUILDQ_TICKET"] = "ticket-1"
        ports.proc.programs["ps"] = lambda call: (0, Result(0, f"{ports.pid} 700\n700 500\n500 1\n1 0\n".encode()))
    before = ports.files.glob(world.q, "*.json")
    with pytest.raises(Served) as error:
        command(ports, "ccjin", args)
    assert error.value.code == 2
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and lines[0].startswith("ccdan slot: ")
    assert f"ccjin {args[0]} refused: [land] jin = 0" in lines[0]
    assert ports.files.glob(world.q, "*.json") == before
    assert "CODETEAM_SLOT_TICKET" not in ports.env
    assert ("CODETEAM_SLOT_HELD" in ports.env) == (mode == "held")


@pytest.mark.parametrize("args,jin,manifest_set,location", [
    pytest.param(["prove"], 2, True, "team", id="jin-two-prove"),
    pytest.param(["prove"], 0, False, "team", id="manifest-unset-prove"),
    pytest.param(["show"], 0, True, "team", id="jin-zero-show"),
    pytest.param(["prove", "--plan"], 0, True, "team", id="jin-zero-plan"),
    pytest.param(["prove"], 0, True, "outside", id="outside-team-prove"),
])
def test_command_jin_off_allows(ports, world, args, jin, manifest_set, location):
    root = ports.home / "team"
    ports.cwd = root / "checkout" if location == "team" else ports.home / "elsewhere" / "repo"
    ports.git.init(str(ports.cwd))
    manifest = ports.home / "example.toml"
    ports.files.write_text(manifest, f'worktree_root = "{root}"\n[land]\njin = {jin}\n')
    ports.env.update(ZONE_CCJIN="/tools/ccjin", CODETEAM_QUEUE_DIR=str(world.q), CODETEAM_SLOT_HELD="1")
    if manifest_set:
        ports.env["CODETEAM_MANIFEST"] = str(manifest)
    assert command(ports, "ccjin", args) == ["/tools/ccjin", *args]
