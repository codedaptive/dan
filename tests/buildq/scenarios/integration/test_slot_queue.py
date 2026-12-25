# codechi:test zit
"""Slot admission, delayed grants and fallbacks using the queue's actual file protocol."""
import json
import signal
from pathlib import Path

import pytest
from dan.buildq.slot.admission import claim_fallback, write_job
from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.real_tool import real_tool
from dan.buildq.slot.client import command
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.record_exit import record_exit
from dan.buildq.slot.run_tool import run_tool
from dan.model.errors import ToolNotFound
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.buildq import child, locked


@pytest.fixture
def cargo(ports, tmp_path):
    tool = tmp_path / "tools/cargo"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "cargo", mode=0o700)
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
    ports.cwd = Path("/work/team-x/proj")
    ports.git.init(str(ports.cwd))
    return str(tool)


def execute(ports, tool, args, code):
    ports.proc.programs[tool] = lambda call: (0, Result(code))
    status = run_tool(ports, ForwardSignals(ports), tool, args)
    assert status == code
    return status


@pytest.mark.parametrize("case", ["grant", "position", "warm", "warming", "slow", "no-session", "outside"])
def test_grant(ports, world, cargo, case, capsys):
    if case != "no-session":
        ports.env[env_name("CODETEAM_SESSION")] = "s1"
    if case == "outside":
        ports.cwd = ports.home
    if case == "warming":
        ports.env[env_name("CODETEAM_WARMING")] = "1"
    lock = ports.cwd / ".git/codeteam-warm.lock"
    world.files.ensure_folder(lock.parent)
    def update(**fields):
        path, = world.files.glob(world.q, "*.json")
        row = json.loads(world.files.read_text(path))
        assert row["env"] == {}
        world.write(path, row | fields)

    def launch(call):
        assert call.new_session and call.cwd == "/"
        assert call.env[env_name("CODETEAM_QUEUE_DIR")] == str(world.q)
        ports.clock.call_later(.3, lambda: world.files.lock(world.q / ".runner.lock"))
        return 0, Result(0)

    if case == "slow":
        ports.env[env_name("CODETEAM_BUILDQ_LAUNCH")] = "launch"
        ports.proc.programs["launch"] = launch
    else:
        world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})
    if case == "position":
        ports.clock.call_later(.1, lambda: update(position=2))
    if case == "warm":
        ports.clock.call_later(.1, lambda: update(hold="warm"))
    ports.clock.call_later(.5, lambda: update(state="running", started=ports.clock.now()))
    with locked(world.files, lock):
        argv = command(ports, "cargo", ["build"])
    assert argv[3:] == [cargo, "build"]
    path = Path(argv[2])
    row = world.read(path.stem)
    assert row["kind"] == "slot" and row["class"] == "dev" and row["pid"] == ports.pid
    assert row["binary"] == cargo
    assert row["command"] == ["cargo", "build"] and row["tool"] == "cargo" and row["key"] == "slot cargo"
    assert row["worktree"] == (None if case == "outside" else str(ports.cwd))
    assert row["team"] == (None if case == "outside" else "team-x")
    assert row["session"] == (None if case == "no-session" else "s1")
    assert row["warm_lock"] == (None if case in ("outside", "warming") else str(lock))
    assert ports.clock.now() >= row["started"] >= row["submitted"] + .4
    assert not row["fallback"] and world.files.info(path).mode == 0o600
    assert ports.env[env_name("CODETEAM_SLOT_HELD")] == "1"
    assert ports.env.get(env_name("CODETEAM_SLOT_TICKET")) == path.stem
    if case == "slow":
        assert sum(p.invocation.argv[0] == "launch" for p in ports.proc.processes.values()) == 1
    err = capsys.readouterr().err
    if case in ("position", "warm"):
        assert "A build share is free. Starting." in err
        assert err.count("still being warmed (ccdan's make warm" if case == "warm" else "number 2") == 1
    record_exit(ports, path, execute(ports, cargo, argv[4:], 7))
    saved = world.read(path.stem)
    assert saved["state"] == "done" and saved["exit"] == 7 and saved["env"] == {}
    assert sum(p.invocation.argv[0] == cargo for p in ports.proc.processes.values()) == 1


@pytest.mark.parametrize("cls,count,dev_running,expected_running,expected_queued", [
    pytest.param("dev", 10, 0, 8, 2, id="dev-budget-eight"),
    pytest.param("land", 3, 8, 2, 1, id="land-guarantee-over-full-dev-budget"),
])
def test_cctao_queue_budget(ports, world, runner, cls, count, dev_running, expected_running, expected_queued):
    from dan.buildq.runner.constants import SHARES
    from dan.buildq.runner.guard import Guard
    from dan.model.queue import Config

    for i in range(dev_running):
        world.put(f"dev-{i}", cls="dev", kind="slot", state="running", started=1,
                  worktree=f"/work/team-a/dev-{i}", cost=1)
    for i in range(count):
        world.put(f"check-{i}", cls=cls, kind="slot", tool="cctao", command=["cctao", "check"],
                  worktree=f"/work/team-a/tree-{i}", cost=1, submitted=i)
    runner.jobs = {row["ticket"]: row for row in runner.queue.all()}
    cfg = Config(budget=8, shares=SHARES, swap_max=0.9, retention_hours=24, slot_cost=1)
    runner.start_jobs(cfg, Guard(swap=0.0, swap_max=0.9))
    states = [world.read(f"check-{i}")["state"] for i in range(count)]
    assert states.count("running") == expected_running
    assert states.count("queued") == expected_queued


@pytest.mark.parametrize("name,args,env", [
    pytest.param("cargo", ["build"], {env_name("CODETEAM_SLOT_TICKET"): "parent"}, id="cargo-verified-ticket"),
    pytest.param("cargo", ["build"], {env_name("CODETEAM_BUILDQ_TICKET"): "x"}, id="cargo-ticket"),
    pytest.param("cargo", ["clippy", "--version"], {}, id="cargo-clippy-version"),
    pytest.param("cargo", ["build", "--help"], {}, id="cargo-build-help"),
    pytest.param("cargo", ["check", "-V"], {}, id="cargo-check-version"),
    pytest.param("ccjin", ["prove"], {env_name("CODETEAM_SLOT_TICKET"): "parent"}, id="ccjin-verified-ticket"),
    pytest.param("ccjin", ["tests-for", "lib/x.py", "--json"], {env_name("CODETEAM_SLOT_TICKET"): "parent"},
                 id="ccjin-tests-for-verified-ticket")])
def test_direct(ports, cargo, name, args, env):
    from dan.testing.buildq import held_slot

    queue = ports.root / "run/queue"
    ticket = env.get(env_name("CODETEAM_BUILDQ_TICKET"), "parent")
    if env:
        held_slot(ports, queue, ticket)
        if env_name("CODETEAM_BUILDQ_TICKET") in env:
            del ports.env[env_name("CODETEAM_SLOT_TICKET")]
    tool = cargo if name == "cargo" else str(Path(cargo).parent / name)
    if name == "ccjin":
        ports.files.write_atomic(Path(tool), "ccjin", mode=0o700)
    ports.env.update(env)
    assert command(ports, name, args) == [tool, *args]
    assert ports.env.items() >= env.items()
    assert execute(ports, tool, args, 7) == 7
    assert ports.files.glob(queue, "*.json") == ([queue / f"{ticket}.json"] if env else [])


@pytest.fixture
def fail_job_reads(ports, monkeypatch):
    def install(count, target, *, skip=0):
        read_text = ports.files.read_text
        failed = []
        seen = 0

        def read(path, **kwargs):
            nonlocal seen
            path = Path(path)
            if path == target or (path.parent == target and path.suffix == ".json"):
                seen += 1
                if skip < seen <= skip + count:
                    failed.append(path)
                    raise OSError("job read failed")
            return read_text(path, **kwargs)

        monkeypatch.setattr(ports.files, "read_text", read)
        return failed

    return install


@pytest.mark.parametrize("case", ["missing", "never-alive", "stale", "separator", "joined-read-error"])
@pytest.mark.parametrize("code", [0, 7, -signal.SIGTERM])
def test_fallback(ports, cargo, case, code, capsys, fail_job_reads):
    q = ports.root / "run/queue"
    if case == "joined-read-error":
        failed_reads = fail_job_reads(1, q)
    if case == "stale":
        ports.files.ensure_folder(q, private=True)
        ports.files.lock(q / ".runner.lock")
        ports.files.write_atomic(q.parent / "queue-runner.json", '{"beat":1}')
    elif case == "never-alive":
        ports.env.update({env_name("CODETEAM_BUILDQ_LAUNCH"): "dead", env_name("CODETEAM_BUILDQ_START_WAIT"): ".3"})
        ports.proc.programs["dead"] = lambda call: (0, Result(0))
    args = ["run", "--", "--version"] if case == "separator" else ["build"]
    argv = command(ports, "cargo", args)
    assert argv[3:] == [cargo, *args] and ports.env[env_name("CODETEAM_SLOT_HELD")] == "1"
    assert "ccdan slot: build queue unavailable" in capsys.readouterr().err
    path = Path(argv[2])
    if case == "joined-read-error":
        assert failed_reads == [path]
    row = json.loads(ports.files.read_text(path))
    assert row["fallback"] and row["env"] == {} and row["state"] == "running"
    record_exit(ports, path, execute(ports, cargo, args, code))
    row = json.loads(ports.files.read_text(path))
    assert (row["state"], row["exit"]) == ("done", code)
    assert row["exit_reason"] == ("killed by SIGTERM" if code < 0 else None)
    assert ports.files.info(q).mode == 0o700 and not ports.files.exists(q.parent / "slots")
    assert not any(p.invocation.argv[0] == "tmutil" for p in ports.proc.processes.values())


@pytest.mark.parametrize("case", ["never-alive", "stale", "unwritable", "joined-read-error", "joined-read-error-twice"])
def test_no_fallback_on_queue_fault(ports, cargo, case, capsys, fail_job_reads):
    q = ports.root / "run/queue"
    ports.env[env_name("CODETEAM_SLOT_NO_FALLBACK")] = "1"
    if case in ("joined-read-error", "joined-read-error-twice"):
        count = 2 if case == "joined-read-error-twice" else 1
        failed_reads = fail_job_reads(count, q)
    if case == "stale":
        ports.files.ensure_folder(q, private=True)
        ports.files.lock(q / ".runner.lock")
        ports.files.write_atomic(q.parent / "queue-runner.json", '{"beat":1}')
    elif case == "never-alive":
        ports.env.update({env_name("CODETEAM_BUILDQ_LAUNCH"): "dead", env_name("CODETEAM_BUILDQ_START_WAIT"): ".3"})
        ports.proc.programs["dead"] = lambda call: (0, Result(0))
    elif case == "unwritable":
        ports.files.write_atomic(ports.home / "blocked", "existing")
        q = ports.home / "blocked/queue"
        ports.env[env_name("CODETEAM_QUEUE_DIR")] = str(q)
    with pytest.raises(AlwaysRefused) as refused:
        command(ports, "cargo", ["build"])
    assert refused.value.code == 7
    message = str(refused.value)
    assert len(message.splitlines()) == 1 and message.startswith("ccdan slot: ")
    assert "ARGV did not start" in message
    assert "running the build now" not in capsys.readouterr().err
    if case == "unwritable":
        assert ports.files.read_text(ports.home / "blocked") == "existing"
        assert not ports.files.exists(q)
    else:
        path, = ports.files.glob(q, "*.json")
        if case in ("joined-read-error", "joined-read-error-twice"):
            assert failed_reads == [path] * count
            assert refused.value.job_file == path
        row = json.loads(ports.files.read_text(path))
        withdrawn = case != "joined-read-error-twice"
        assert row["state"] == ("broken" if withdrawn else "queued") and not row.get("fallback")
        assert message.endswith(f"job {path.stem} could not be withdrawn and is left for the runner to settle") != withdrawn


@pytest.mark.parametrize("no_fallback", [False, True], ids=["fallback", "no-fallback"])
def test_joined_twin_read_error_preserves_job(ports, world, cargo, fail_job_reads, no_fallback):
    twin = world.q / "twin.json"
    pid = child(ports.proc, 0, 60)
    world.put("twin", kind="slot", state="queued", tool="cargo", command=["cargo", "build"],
              worktree="/work/team-x/proj", cwd="/work/team-x/proj", pid=pid)
    original = ports.files.read_bytes(twin)
    failed_reads = fail_job_reads(1, twin, skip=2)
    if no_fallback:
        ports.env[env_name("CODETEAM_SLOT_NO_FALLBACK")] = "1"
        with pytest.raises(AlwaysRefused) as refused:
            command(ports, "cargo", ["build"])
        assert refused.value.code == 7
        assert refused.value.job_file is None
    else:
        assert command(ports, "cargo", ["build"]) == [cargo, "build"]
    assert failed_reads == [twin]
    assert ports.files.glob(world.q, "*.json") == [twin]
    assert ports.files.read_bytes(twin) == original


def test_grant_wins_stale_heartbeat_race(ports, world, cargo):
    path, _ = write_job(ports, world.q, "cargo", ["build"])
    world.write(path, world.read(path.stem) | {"state": "running"})
    before = world.files.read_bytes(path)
    assert claim_fallback(ports, world.q, path, "stale") == "running"
    assert world.files.read_bytes(path) == before
    record_exit(ports, path, execute(ports, cargo, ["build"], 7))
    assert world.read(path.stem)["state"] == "done" and not world.read(path.stem)["fallback"]


def test_unwritable_queue(ports, cargo, capsys):
    ports.files.write_atomic(ports.home / "blocked", "existing")
    ports.env[env_name("CODETEAM_QUEUE_DIR")] = str(ports.home / "blocked/queue")
    assert command(ports, "cargo", ["build"]) == [cargo, "build"]
    assert "ccdan slot: build queue unavailable" in capsys.readouterr().err
    assert ports.files.read_text(ports.home / "blocked") == "existing"
    assert execute(ports, cargo, ["build"], 7) == 7


@pytest.mark.parametrize("jobs,expected,grant", [
    pytest.param(None, "4", False, id="default-fallback"),
    pytest.param("3", "3", False, id="configured-fallback"),
    pytest.param(None, "4", True, id="default-no-fallback-granted"),
    pytest.param("3", "3", True, id="configured-no-fallback-granted"),
])
def test_jobs_per_slot(ports, cargo, jobs, expected, grant, request):
    if jobs:
        ports.env[env_name("CODETEAM_JOBS_PER_SLOT")] = jobs
    if grant:
        world = request.getfixturevalue("world")
        ports.env[env_name("CODETEAM_SLOT_NO_FALLBACK")] = "1"
        world.files.lock(world.q / ".runner.lock")
        world.write(world.beat, {"beat": ports.clock.now()})
        def update():
            path, = world.files.glob(world.q, "*.json")
            world.write(path, json.loads(world.files.read_text(path)) | {"state": "running", "started": ports.clock.now()})
        ports.clock.call_later(.5, update)
    argv = command(ports, "cargo", ["build"])
    if grant:
        row = world.read(Path(argv[2]).stem)
        assert row["state"] == "running" and row["fallback"] is False
    assert ports.env["CARGO_BUILD_JOBS"] == expected


def test_no_wrapper_recursion(ports, cargo):
    wrappers = [ports.home / x for x in ("A", "B")]
    for folder in wrappers:
        ports.files.ensure_folder(folder)
        ports.files.write_atomic(folder / "cargo", 'exec "$(dirname "$0")/codeteam-slot" cargo "$@"', mode=0o700)
    ports.env["PATH"] = ":".join(map(str, [*wrappers, Path(cargo).parent]))
    assert command(ports, "cargo", ["--version"]) == [cargo, "--version"]
    assert execute(ports, cargo, ["--version"], 7) == 7 and len(ports.proc.processes) == 1
    ports.env["PATH"] = ":".join(map(str, wrappers))
    with pytest.raises(ToolNotFound, match="ccdan slot: no real cargo"):
        real_tool(ports, "cargo")
