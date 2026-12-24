# codechi:test zut
from pathlib import Path
from unittest.mock import patch

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_warm_zone import cmd_warm_zone


@pytest.mark.parametrize("launch,expected", [
    ("~/fake-launchctl", "fake-launchctl"),
    ("/x/fake-launchctl", "/x/fake-launchctl"),
])
def test_start_runner_launch_path(zone_ports, tmp_path, monkeypatch, launch, expected):
    calls = []

    def run(*args, **kwargs):
        calls.append((args, kwargs))
        from dan.model.process import Result
        return Result(0)

    zone_ports.env["HOME"] = str(tmp_path)
    zone_ports.env[env_name("CODETEAM_BUILDQ_LAUNCH")] = launch
    monkeypatch.setattr(zone_ports.proc, "run", run)
    result = zone_ports.rules.start_runner(zone_ports, tmp_path / "queue", agents=tmp_path / "agents")
    assert len(calls) == 1
    assert calls[0][0][0] == [str(tmp_path / expected), "kickstart"]
    assert result is None


@pytest.mark.parametrize(
    "manifest,override,locked,spawned,caller_env,output",
    [
        pytest.param(None, False, False, False, "default", "nothing to build", id="nothing-to-build"),
        pytest.param("rust/Cargo.toml", False, False, True, "default", None, id="rust"),
        pytest.param("Package.swift", False, False, True, "default", None, id="swift"),
        pytest.param("rust/Cargo.toml", False, True, False, "default", "already running", id="lock-held"),
        pytest.param("Package.swift", True, False, True, "default", None, id="zone-override"),
        pytest.param("rust/Cargo.toml", False, False, True, "hostile", None, id="caller-env-and-manifest"),
        pytest.param(None, False, False, False, "unset", "nothing to build", id="zone-unset"),
    ],
)
def test_cmd_warm_zone(checkout, zone_ports, tmp_path, manifest, override, locked, spawned, caller_env, output):
    zone_ports.env["HOME"] = str(tmp_path)
    if caller_env == "unset":
        zone_ports.env.pop(env_name("CODETEAM_ZONE"), None)
    else:
        zone_ports.env[env_name("CODETEAM_ZONE")] = "default"
    if caller_env == "hostile":
        zone_ports.files.write_atomic(tmp_path / "team.toml", '[env]\nWARM_PROBE = "~/probe"\nCARGO_TARGET_DIR = "/manifest/target"\n'
                                     f'{env_name("CODETEAM_CARGO_TARGET")} = "0"\nMOOT_SWIFT_XCODE = "0"\n')
        zone_ports.env.update({
            env_name("CODETEAM_MANIFEST"): str(tmp_path / "team.toml"),
            "CARGO_TARGET_DIR": "/elsewhere/target",
            env_name("CODETEAM_CARGO_TARGET"): "0",
            "MOOT_SWIFT_XCODE": "0",
        })
    zone = "chosen" if override else "default"
    if manifest:
        checkout.write(f"{zone}/{manifest}", "")
    lock = Path(zone_ports.git.git_dir(str(checkout.root))) / "codeteam-warm-zone.lock"
    if locked:
        assert zone_ports.files.lock(lock, timeout=0) is not None
    zone_ports.proc.programs["nice"] = lambda call: (3600, Result(0))
    args = [str(checkout.root)]
    if override:
        args.extend(["--zone", "chosen"])

    descriptors = []
    lock_descriptor = zone_ports.files.lock_descriptor

    def capture_descriptor(token):
        descriptor = lock_descriptor(token)
        descriptors.append(descriptor)
        return descriptor

    with (patch.object(zone_ports.proc, "spawn_detached", wraps=zone_ports.proc.spawn_detached) as spawn,
          patch.object(zone_ports.files, "lock", wraps=zone_ports.files.lock) as acquire,
          patch.object(zone_ports.files, "lock_descriptor", wraps=zone_ports.files.lock_descriptor) as descriptor):
        descriptor.side_effect = capture_descriptor
        result = checkout.run(cmd_warm_zone, *args)

    assert result.returncode == 0
    assert spawn.call_count == int(spawned)
    assert len(zone_ports.proc.processes) == int(spawned)
    if not spawned:
        lines = (result.stdout + result.stderr).splitlines()
        assert len(lines) == 1
        assert output in lines[0]
        return
    process, = zone_ports.proc.processes.values()
    call = process.invocation
    acquire.assert_called_once_with(lock, timeout=0)
    descriptor.assert_called_once()
    assert descriptors[0] in call.pass_fds
    assert call.new_session
    assert call.argv[:3] == ("nice", "-n", "10")
    assert "make" in call.argv
    assert "warm-build" in call.argv
    assert call.cwd == str(checkout.root)
    assert call.env[env_name("CODETEAM_ZONE")] == zone
    assert call.env[env_name("CODETEAM_WARMING")] == "1"
    assert call.env[env_name("CODETEAM_SLOT_CLASS")] == "dev"
    assert call.env["CARGO_TARGET_DIR"] == str(checkout.root / "cargo-target")
    assert call.env[env_name("CODETEAM_CARGO_TARGET")] == "1"
    assert call.env["MOOT_SWIFT_XCODE"] == "1"
    if caller_env == "hostile":
        assert call.env["WARM_PROBE"] == str(tmp_path / "probe")
    assert process.ends > zone_ports.clock.monotonic()
