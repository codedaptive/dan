# codechi:test zit
from pathlib import Path

import pytest
from dan.buildq.slot.client import command
from dan.paths.env_name import env_name
from dan.testing.buildq import child, held_slot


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
def test_nested_builds_use_parent_slot(ports, tmp_path, tool, calls, expected, jobs, expected_jobs):
    stub = tmp_path / "stub"
    ports.files.ensure_folder(stub)
    fake = stub / tool
    ports.files.write_atomic(fake, tool, mode=0o755)
    queue = tmp_path / "queue"
    held_slot(ports, queue)
    ports.env["PATH"] = str(stub)
    if jobs:
        ports.env[env_name("CODETEAM_JOBS_PER_SLOT")] = jobs
    commands = [command(ports, tool, args) for args in calls]
    assert [" ".join(argv[argv.index(str(fake)) + 1:]) for argv in commands] == expected
    assert ports.files.glob(queue, "*.json") == [queue / "parent.json"]
    if tool == "xcodebuild":
        assert len(commands) == 2
        assert all(argv[:2] == [ports.python, str(ports.root / "bin/buildq/slot/xcodebuild_watch.py")] for argv in commands)
    else:
        assert all(argv[0] == str(fake) for argv in commands)
    if expected_jobs:
        assert ports.env["CARGO_BUILD_JOBS"] == expected_jobs
        assert ports.env["RUST_TEST_THREADS"] == expected_jobs
        assert ports.env[env_name("CODETEAM_SLOT_TICKET")] == "parent"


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
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_QUEUE_DIR"): str(queue)})
    if held:
        held_slot(ports, queue)
    assert command(ports, "cctao", args) == [str(tool), *args]
    assert ports.files.glob(queue, "*.json") == ([queue / "parent.json"] if held else [])


@pytest.mark.parametrize("name,marker,owner,kind,waits", [
    pytest.param("ccjin", env_name("CODETEAM_BUILDQ_TICKET"), "same", "run", False, id="runner-ticket-same-process"),
    pytest.param("ccjin", env_name("CODETEAM_BUILDQ_TICKET"), "ancestor", "run", False, id="runner-ticket-grandchild"),
    pytest.param("ccjin", env_name("CODETEAM_BUILDQ_TICKET"), "unwritten", "run", False, id="runner-ticket-child-start"),
    pytest.param("ccjin", env_name("CODETEAM_BUILDQ_TICKET"), "fallback-unstamped", "run", True, id="no-start-time-not-verified"),
    pytest.param("ccjin", env_name("CODETEAM_BUILDQ_TICKET"), "fallback-stamped", "run", False, id="fallback-stamped-held"),
    pytest.param("ccjin", env_name("CODETEAM_SLOT_TICKET"), "ancestor", "slot", False, id="slot-ticket-grandchild"),
    pytest.param("ccjin", env_name("CODETEAM_BUILDQ_TICKET"), "unrelated", "run", True, id="unrelated-pid-waits"),
    pytest.param("ccjin", env_name("CODETEAM_BUILDQ_TICKET"), "reused", "run", True, id="reused-pid-new-ticket"),
    pytest.param("ccjin", env_name("CODETEAM_BUILDQ_TICKET"), "dead", "run", True, id="dead-pid-new-ticket"),
    pytest.param("ccjin", env_name("CODETEAM_SLOT_HELD"), "flag", "slot", True, id="ccjin-held-flag-alone"),
    pytest.param("cctao", env_name("CODETEAM_SLOT_HELD"), "flag", "slot", True, id="cctao-held-flag-alone"),
    pytest.param("xcodebuild", env_name("CODETEAM_SLOT_HELD"), "flag", "slot", True, id="xcodebuild-held-flag-alone"),
    pytest.param("xcodebuild", env_name("CODETEAM_BUILDQ_TICKET"), "missing", "run", True, id="xcodebuild-missing-job"),
    pytest.param("ccjin", env_name("CODETEAM_BUILDQ_TICKET"), "missing", "run", True, id="ccjin-missing-job"),
    pytest.param("cctao", env_name("CODETEAM_BUILDQ_TICKET"), "missing", "run", True, id="cctao-missing-job"),
    *[pytest.param(name, env_name(marker), owner, kind, waits, id=f"{name}-{case}")
      for name in ("cargo", "swift")
      for marker, owner, kind, waits, case in (
          ("CODETEAM_SLOT_HELD", "flag", "slot", True, "held-flag-alone"),
          ("CODETEAM_BUILDQ_TICKET", "same", "run", False, "same-process"),
          ("CODETEAM_SLOT_TICKET", "ancestor", "slot", False, "ancestor"),
          ("CODETEAM_BUILDQ_TICKET", "dead", "run", True, "dead-pid"),
          ("CODETEAM_BUILDQ_TICKET", "reused", "run", True, "reused-pid"),
          ("CODETEAM_BUILDQ_TICKET", "missing", "run", True, "missing-job"),
      )],
])
def test_gated_tool_uses_held_ticket(ports, world, tmp_path, name, marker, owner, kind, waits):
    from dan.model.process import Result

    ports.pid = child(ports.proc, 0, 60)
    ancestor = child(ports.proc, 0, 0 if owner == "dead" else 60)
    unrelated = child(ports.proc, 0, 60)
    pid = ports.pid if owner == "same" else unrelated if owner == "unrelated" else ancestor
    submitted = ports.clock.now() - (10 if owner == "reused" else 0)
    if owner == "reused":
        assert ports.proc.pid_alive(pid) and not ports.proc.pid_alive(pid, started=submitted + 1)
    elif owner == "dead":
        assert not ports.proc.pid_alive(pid)
    else:
        assert ports.proc.pid_alive(pid, started=submitted)
    ticket = "ticket-1"
    job = dict(state="running", kind=kind, pid=None if owner == "unwritten" else pid, submitted=submitted, started=submitted)
    if owner == "unwritten":
        ports.clock.call_later(.05, lambda: world.write(world.q / f"{ticket}.json", job | {"pid": ancestor}))
    if owner in ("fallback-unstamped", "fallback-stamped"):
        job["fallback"] = True
    if owner == "fallback-stamped":
        job["pid_stamp"] = submitted
    if kind == "run":
        job["jin2"] = True
    if owner not in ("flag", "missing"):
        world.write(world.q / f"{ticket}.json", job)
    tool = "/tools/ccjin" if name == "ccjin" else str(tmp_path / "tools" / name)
    if name != "ccjin":
        ports.files.ensure_folder(Path(tool).parent)
        ports.files.write_atomic(Path(tool), name, mode=0o755)
    ports.env.update({"ZONE_CCJIN": "/tools/ccjin", "PATH": str(tmp_path / "tools"),
                      env_name("CODETEAM_QUEUE_DIR"): str(world.q), marker: "1" if owner == "flag" else ticket})
    ports.proc.programs["ps"] = lambda call: (0, Result(0, f"{ports.pid} 700\n700 {ancestor}\n{ancestor} 1\n{unrelated} 1\n1 0\n".encode()))
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})

    def grant():
        for path in world.files.glob(world.q, "*.json"):
            row = world.read(path.stem)
            if row["state"] == "queued":
                world.write(path, row | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(.1, grant)
    args = {"ccjin": ["prove", "--level", "zut"], "cctao": ["check"],
            "xcodebuild": ["-scheme", "S", "build"]}.get(name, ["build"])
    expected_args = (["build", "-j", "4"] if name == "swift" else
                     [*args, "-jobs", "4"] if name == "xcodebuild" else args)
    argv = command(ports, name, args)
    new_jobs = [path for path in world.files.glob(world.q, "*.json") if path.stem != ticket]
    assert len(new_jobs) == int(waits)
    if waits:
        watch = ["--watch"] if name == "xcodebuild" else []
        assert argv == [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), str(new_jobs[0]), *watch, tool, *expected_args]
    else:
        assert argv == [tool, *expected_args]


def test_parallel_clippy_tickets_nested_check_held(ports, world, tmp_path):
    stub = tmp_path / "stub"
    ports.files.ensure_folder(stub)
    cargo = str(stub / "cargo")
    ports.files.write_atomic(Path(cargo), "cargo", mode=0o755)
    ports.env.update({"PATH": str(stub), env_name("CODETEAM_QUEUE_DIR"): str(world.q), env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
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
        process = child(ports.proc, 0, 60)
        ports.proc.processes[pid] = ports.proc.processes.pop(process)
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
    ports.env.update({"PATH": str(stub), env_name("CODETEAM_QUEUE_DIR"): str(world.q), env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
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
        assert ports.env[env_name("CODETEAM_SLOT_TICKET")]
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
    ports.env.update({"ZONE_CCJIN": "/tools/ccjin", env_name("CODETEAM_QUEUE_DIR"): str(world.q)})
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
    ports.env.update({"ZONE_CCJIN": "/tools/ccjin", env_name("CODETEAM_QUEUE_DIR"): str(queue)})
    argv = command(ports, "ccjin", ["prove", "--level", "bogus"])
    assert argv == ["/tools/ccjin", "prove", "--level", "bogus"]
    assert ports.files.glob(queue, "*.json") == []


@pytest.mark.parametrize("args,mode", [
    pytest.param(["prove"], "plain", id="prove"),
    pytest.param(["prove"], "held", id="prove-held"),
    pytest.param(["prove"], "inherited", id="prove-inherited"),
    pytest.param(["tests-for", "lib/x.py"], "plain", id="tests-for"),
    pytest.param(["prove", "--plan"], "plain", id="prove-plan"),
])
def test_command_jin_off_refusal(ports, world, capsys, args, mode):
    from dan.buildq.slot.served import Served
    from dan.model.process import Result

    root = ports.home / "team"
    ports.cwd = root / "checkout"
    ports.git.init(str(ports.cwd))
    manifest = ports.home / "example.toml"
    ports.files.write_text(manifest, f'worktree_root = "{root}"\n[land]\njin = 0\n')
    ports.env.update({env_name("CODETEAM_MANIFEST"): str(manifest), env_name("CODETEAM_QUEUE_DIR"): str(world.q),
                      "PATH": "", "ZONE_CCJIN": "/tools/ccjin"})
    if mode == "held":
        ports.env[env_name("CODETEAM_SLOT_HELD")] = "1"
    if mode == "inherited":
        world.write(world.q / "ticket-1.json", dict(state="running", kind="run", pid=500, jin2=True))
        ports.env[env_name("CODETEAM_BUILDQ_TICKET")] = "ticket-1"
        ports.proc.programs["ps"] = lambda call: (0, Result(0, f"{ports.pid} 700\n700 500\n500 1\n1 0\n".encode()))
    before = ports.files.glob(world.q, "*.json")
    with pytest.raises(Served) as error:
        command(ports, "ccjin", args)
    assert error.value.code == 2
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and lines[0].startswith("ccdan slot: ")
    assert f"ccjin {args[0]} refused: [land] jin = 0" in lines[0]
    assert ports.files.glob(world.q, "*.json") == before
    assert env_name("CODETEAM_SLOT_TICKET") not in ports.env
    assert (env_name("CODETEAM_SLOT_HELD") in ports.env) == (mode == "held")


@pytest.mark.parametrize("args,jin,manifest_set,location", [
    pytest.param(["prove"], 2, True, "team", id="jin-two-prove"),
    pytest.param(["prove"], 0, False, "team", id="manifest-unset-prove"),
    pytest.param(["show"], 0, True, "team", id="jin-zero-show"),
    pytest.param(["prove"], 0, True, "outside", id="outside-team-prove"),
])
def test_command_jin_off_allows(ports, world, args, jin, manifest_set, location):
    root = ports.home / "team"
    ports.cwd = root / "checkout" if location == "team" else ports.home / "elsewhere" / "repo"
    ports.git.init(str(ports.cwd))
    manifest = ports.home / "example.toml"
    ports.files.write_text(manifest, f'worktree_root = "{root}"\n[land]\njin = {jin}\n')
    ports.env.update(ZONE_CCJIN="/tools/ccjin")
    held_slot(ports, world.q)
    if manifest_set:
        ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    assert command(ports, "ccjin", args) == ["/tools/ccjin", *args]
