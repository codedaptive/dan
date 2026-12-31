# codechi:test zit
from pathlib import Path

import pytest
from dan.buildq.slot.client import command
from dan.paths.env_name import env_name


@pytest.mark.parametrize("always,mode", [
    pytest.param(False, "inherited", id="inherited"),
    pytest.param(True, "inherited", id="always-inherited"),
    pytest.param(True, "queued", id="always-queued"),
])
def test_command_sync_before_dispatch(ports, world, tmp_path, always, mode):
    from unittest.mock import Mock

    from dan.buildq.slot.always_command import always_command
    from dan.testing.buildq import held_slot

    tool = tmp_path / "tools" / "ccjin"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "tool", mode=0o755)
    ports.git.init(str(ports.cwd))
    ports.env.update({"PATH": str(tool.parent), "ZONE_CCJIN": str(tool), "TEST_SYNC_HANDOFF": "pending",
                      env_name("CODETEAM_QUEUE_DIR"): str(world.q)})
    if mode == "inherited":
        held_slot(ports, world.q, ticket="ticket-1")
    else:
        world.files.lock(world.q / ".runner.lock")
        world.write(world.beat, {"beat": ports.clock.now()})

        def grant():
            path, = world.files.glob(world.q, "*.json")
            world.write(path, world.read(path.stem) | {"state": "running", "started": ports.clock.now()})

        ports.clock.call_later(.1, grant)
    before = world.files.glob(world.q, "*.json")
    batch = Mock()

    def sync(cwd, env):
        assert cwd == Path(ports.cwd)
        assert world.files.glob(world.q, "*.json") == before
        env.pop("TEST_SYNC_HANDOFF")
        env["TEST_SYNC_COMPLETE"] = "yes"
        return True

    batch.before_slot.side_effect = sync
    ports.ting_sync = Mock(return_value=batch)
    args = ["prove", "--level", "zut"]
    argv = always_command(ports, None, ["ccjin", *args]) if always else command(ports, "ccjin", args)
    assert argv[-4:] == [str(tool), *args]
    assert ports.env["TEST_SYNC_COMPLETE"] == "yes"
    assert "TEST_SYNC_HANDOFF" not in ports.env
    assert len(world.files.glob(world.q, "*.json")) == 1
    batch.before_slot.assert_called_once()


@pytest.mark.parametrize("mode", [
    pytest.param("queued", id="queued"),
    pytest.param("inherited", id="inherited"),
    pytest.param("disabled", id="disabled"),
])
def test_always_command_sync_refusal(ports, world, mode):
    from unittest.mock import Mock

    from dan.buildq.slot.always_command import always_command
    from dan.buildq.slot.always_refused import AlwaysRefused
    from dan.testing.buildq import held_slot

    if mode == "disabled":
        root = ports.home / "team"
        ports.cwd = root / "checkout"
        manifest = ports.home / "example.toml"
        ports.files.write_text(manifest, f'worktree_root = "{root}"\n[land]\njin = 0\n')
        ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    ports.git.init(str(ports.cwd))
    ports.env[env_name("CODETEAM_QUEUE_DIR")] = str(world.q)
    if mode == "inherited":
        held_slot(ports, world.q, ticket="ticket-1")
    before = {path: world.read(path.stem) for path in world.files.glob(world.q, "*.json")}
    batch = Mock()
    batch.before_slot.return_value = False
    ports.ting_sync = Mock(return_value=batch)
    ports.proc.programs["/tools/ccjin"] = lambda call: pytest.fail("ccjin started before sync")

    with pytest.raises(AlwaysRefused) as error:
        always_command(ports, None, ["ccjin", "prove", "--level", "zut"])

    assert error.value.code == (2 if mode == "disabled" else 7)
    assert {path: world.read(path.stem) for path in world.files.glob(world.q, "*.json")} == before
    if mode == "disabled":
        ports.ting_sync.assert_not_called()
    else:
        assert "ARGV did not start" in str(error.value)
        batch.before_slot.assert_called_once_with(Path(ports.cwd), ports.env)
