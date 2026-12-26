# codechi:test zit
from pathlib import Path

import pytest
from dan.buildq.slot.client import command
from dan.paths.env_name import env_name
from dan.testing.buildq import held_slot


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
    from dan.testing.buildq import child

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
        ports.pid = child(ports.proc, 0, 60)
        holder = child(ports.proc, 0, 60)
        middle = child(ports.proc, 0, 60)
        ports.proc.processes[ports.pid].parent = middle
        ports.proc.processes[middle].parent = holder
        world.write(world.q / "ticket-1.json", dict(state="running", kind="run", pid=holder, jin2=True))
        ports.env[env_name("CODETEAM_BUILDQ_TICKET")] = "ticket-1"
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
    before = ports.files.glob(world.q, "*.json")
    prefix = [ports.python, str(ports.root / "bin/buildq/slot/run_tool.py"), "--held-prove"] if args[0] == "prove" else []
    assert command(ports, "ccjin", args) == [*prefix, "/tools/ccjin", *args]
    assert ports.files.glob(world.q, "*.json") == before


@pytest.mark.parametrize("exits,expected,runs,remains,jin,owner", [
    pytest.param([5, 0], 0, 2, False, None, False, id="repeat-success"),
    pytest.param([5, 5], 5, 2, True, None, False, id="repeat-work-remains"),
    pytest.param([0], 0, 1, False, None, False, id="success"),
    pytest.param([3], 3, 1, False, None, False, id="failure"),
    pytest.param([-15], -15, 1, False, None, False, id="signal"),
    pytest.param([5, -15], -15, 2, False, None, False, id="repeat-signal"),
    pytest.param([4], 4, 1, False, 2, True, id="jin2-exit-four-held-owner"),
    pytest.param([4], 4, 1, False, 2, False, id="jin2-exit-four-no-owner"),
    pytest.param([4], 4, 1, False, 2, "gone", id="jin2-exit-four-owner-gone"),
    pytest.param([4], 4, 1, False, 2, "different", id="jin2-exit-four-owner-worktree"),
    pytest.param([4], 4, 1, False, 2, "locked", id="jin2-exit-four-owner-lock-wait"),
    pytest.param([4], 4, 1, False, 2, "queued-locked", id="jin2-queued-owner-lock-wait"),
    pytest.param([4], 4, 1, False, 1, True, id="jin1-exit-four-held-owner"),
])
def test_held_prove(ports, world, capsys, exits, expected, runs, remains, jin, owner):
    from dan.buildq.slot.forward_signals import ForwardSignals
    from dan.buildq.slot.held_prove import held_prove
    from dan.model.process import Result
    from dan.paths.fault_log import fault_log_path

    ports.git.init(str(ports.cwd))
    if jin is not None:
        manifest = ports.home / "example.toml"
        ports.files.write_text(manifest, f"[land]\njin = {jin}\n")
        ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    if owner:
        held_slot(ports, world.q, ticket="O")
        worktree = ports.cwd.parent / "other-worktree" if owner == "different" else ports.cwd
        original = world.put("O", kind="slot", state="running", pid=ports.pid, worktree=str(worktree))
    if owner in ("locked", "queued-locked"):
        ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "5"
    calls = []
    def run(call):
        calls.append(call.argv)
        if owner == "gone":
            ports.files.remove(world.q / "O.json")
        if owner in ("locked", "queued-locked"):
            lock = ports.files.lock(world.q / ".lock")
            ports.clock.call_later(5.1 if owner == "queued-locked" else 10, lambda: ports.files.unlock(lock))
        return 0, Result(exits[len(calls) - 1] if len(calls) <= len(exits) else 99)
    ports.proc.programs["/tools/ccjin"] = run
    started = ports.clock.monotonic()
    if owner == "queued-locked":
        from dan.buildq.slot.run_slot_job import run_slot_job

        result = run_slot_job(ports, ForwardSignals(ports), world.q / "O.json", "/tools/ccjin", ["prove"])
        job = world.read("O")
        assert (job["state"], job["exit"], job.get("reason")) == (
            "broken", 4, "ccjin prove exited 4: Jin's setup needs creator")
    else:
        result = held_prove(ports, ForwardSignals(ports), "/tools/ccjin", ["prove"])
    assert result == expected
    assert calls == [("/tools/ccjin", "prove")] * runs
    err = capsys.readouterr().err
    assert (f"Work remains in {ports.cwd}" in err) is remains
    reason = "ccjin prove exited 4: Jin's setup needs creator"
    assert err.count(reason) == int(jin == 2 and expected == 4)
    path = fault_log_path(ports.home)
    if jin == 2 and expected == 4:
        if owner == "locked":
            assert ports.clock.monotonic() - started == 5
            assert world.read("O") == original
            lines = ports.files.read_text(path).splitlines()
            assert len(lines) == 1 and "lock-wait" in lines[0]
            assert reason in lines[0]
        else:
            if owner and owner != "gone":
                job = world.read("O")
                assert (job["state"], job["exit"], job["reason"]) == ("broken", 4, reason)
            assert ports.files.exists(path)
            lines = ports.files.read_text(path).splitlines()
            assert len(lines) == 1 and reason in lines[0]
            folder = worktree if owner and owner != "gone" else ports.cwd
            assert str(folder) in lines[0]
            if owner == "different":
                assert str(ports.cwd) not in lines[0]
    else:
        assert not ports.files.exists(path) or not ports.files.read_text(path)
        if owner:
            assert world.read("O") == original


@pytest.mark.parametrize("exits,expected,remains", [
    pytest.param([5, 0], 0, False, id="repeat-success"),
    pytest.param([5, 5], 5, True, id="repeat-work-remains"),
    pytest.param([-15], -15, False, id="signal"),
    pytest.param([4], 4, False, id="jin2-exit-four-no-owner"),
])
def test_run_tool_held_prove(tmp_path, exits, expected, remains):
    import os
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[4]
    tool = tmp_path / "ccjin"
    counter = tmp_path / "counter"
    tool.write_text("\n".join([
        f"#!{sys.executable}",
        "import os, signal, sys",
        "from pathlib import Path",
        "counter = Path(sys.argv[2])",
        "n = int(counter.read_text()) if counter.exists() else 0",
        "counter.write_text(str(n + 1))",
        f"codes = {exits!r}",
        "code = codes[n] if n < len(codes) else 99",
        "os.kill(os.getpid(), signal.SIGTERM) if code == -15 else sys.exit(code)",
    ]))
    tool.chmod(0o755)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land]\njin = 2\n")
    env = {**os.environ, "HOME": str(tmp_path), env_name("CODETEAM_MANIFEST"): str(manifest),
           env_name("CODETEAM_QUEUE_DIR"): str(tmp_path / "queue"),
           "PYTHONPATH": os.pathsep.join([str(root / "bin"), str(root / "lib")])}
    env.pop(env_name("CODETEAM_SLOT_TICKET"), None)
    env.pop(env_name("CODETEAM_BUILDQ_TICKET"), None)
    result = subprocess.run([sys.executable, str(root / "bin/buildq/slot/run_tool.py"), "--held-prove",
                             str(tool), "prove", str(counter)], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert result.returncode == expected
    assert ("Work remains in" in result.stderr) is remains
    assert int(counter.read_text()) == len(exits)
    if expected == 4:
        from dan.paths.fault_log import fault_log_path

        reason = "ccjin prove exited 4: Jin's setup needs creator"
        assert reason in result.stderr
        path = fault_log_path(tmp_path)
        assert path.exists()
        lines = path.read_text().splitlines()
        assert len(lines) == 1 and reason in lines[0] and str(tmp_path) in lines[0]
