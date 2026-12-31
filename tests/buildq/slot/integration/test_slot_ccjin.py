# codechi:test zit
from pathlib import Path

import pytest
from dan.buildq.slot.client import command
from dan.paths.env_name import env_name
from dan.testing.buildq import held_slot


@pytest.mark.parametrize("plan,estimate", [
    pytest.param(b"size: this proof would run 3 tests, about 45 s by their stored durations.", 0.75, id="selection"),
    pytest.param(b"size: this proof would run 0 tests, about 0 s by their stored durations.", 0.0, id="empty-selection"),
])
def test_ccjin_plan_estimate_is_stored(ports, world, plan, estimate):
    from unittest.mock import Mock

    from dan.model.process import Result

    ports.git.init(str(ports.cwd))
    ports.files.write_text(Path(ports.cwd) / "jin.toml", 'levels = ["zut"]\n')
    ports.env.update({"ZONE_CCJIN": "/tools/ccjin", env_name("CODETEAM_QUEUE_DIR"): str(world.q),
                      "TEST_SYNC_HANDOFF": "pending"})
    batch = Mock()

    def sync(cwd, env):
        assert cwd == Path(ports.cwd)
        env.pop("TEST_SYNC_HANDOFF")
        env["TEST_SYNC_COMPLETE"] = "yes"
        return True

    batch.before_slot.side_effect = sync
    ports.ting_sync = Mock(return_value=batch)
    calls = []

    def select(call):
        calls.append(call)
        return 0, Result(0, plan)

    ports.proc.programs["/tools/ccjin"] = select
    world.files.lock(world.q / ".runner.lock")
    world.write(world.beat, {"beat": ports.clock.now()})

    def grant():
        for path in world.files.glob(world.q, "*.json"):
            row = world.read(path.stem)
            if row["state"] == "queued":
                world.write(path, row | {"state": "running", "started": ports.clock.now()})

    ports.clock.call_later(.1, grant)
    argv = command(ports, "ccjin", ["prove", "--level", "zut"])
    path, = world.files.glob(world.q, "*.json")
    assert world.read(path.stem)["jin_estimate_min"] == estimate
    assert argv[2] == str(path)
    assert len(calls) == 1 and "--plan" in calls[0].argv
    assert calls[0].env["TEST_SYNC_COMPLETE"] == "yes"
    assert "TEST_SYNC_HANDOFF" not in calls[0].env
    assert ports.env["TEST_SYNC_COMPLETE"] == "yes"
    assert "TEST_SYNC_HANDOFF" not in ports.env
    batch.before_slot.assert_called_once()


def test_ccjin_prove_of_undeclared_level_runs_ungated(ports, tmp_path):
    ports.git.init(str(ports.cwd))
    ports.files.write_text(Path(ports.cwd) / "jin.toml", 'levels = ["zut", "zit", "rit"]\n')
    queue = tmp_path / "queue"
    ports.files.ensure_folder(queue)
    ports.env.update({"ZONE_CCJIN": "/tools/ccjin", env_name("CODETEAM_QUEUE_DIR"): str(queue)})
    argv = command(ports, "ccjin", ["prove", "--level", "bogus"])
    assert argv == ["/tools/ccjin", "prove", "--level", "bogus"]
    assert ports.files.glob(queue, "*.json") == []


@pytest.mark.parametrize("mode", [pytest.param("queued", id="queued"), pytest.param("inherited", id="inherited")])
def test_command_sync_refusal(ports, world, mode):
    from unittest.mock import Mock

    from dan.buildq.slot.served import Served

    ports.git.init(str(ports.cwd))
    ports.env.update({"ZONE_CCJIN": "/tools/ccjin", env_name("CODETEAM_QUEUE_DIR"): str(world.q)})
    if mode == "inherited":
        held_slot(ports, world.q, ticket="ticket-1")
    before = {path: world.read(path.stem) for path in world.files.glob(world.q, "*.json")}
    batch = Mock()
    batch.before_slot.return_value = False
    ports.ting_sync = Mock(return_value=batch)
    ports.proc.programs["/tools/ccjin"] = lambda call: pytest.fail("ccjin started before sync")

    with pytest.raises(Served) as error:
        command(ports, "ccjin", ["prove", "--level", "zut"])

    assert error.value.code == 7
    assert {path: world.read(path.stem) for path in world.files.glob(world.q, "*.json")} == before
    batch.before_slot.assert_called_once_with(Path(ports.cwd), ports.env)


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
    from unittest.mock import Mock

    ports.ting_sync = Mock()
    before = ports.files.glob(world.q, "*.json")
    with pytest.raises(Served) as error:
        command(ports, "ccjin", args)
    ports.ting_sync.assert_not_called()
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
