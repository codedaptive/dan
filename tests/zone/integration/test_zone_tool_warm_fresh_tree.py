# codechi:test zit
"""No build tree exists to clone in a new checkout."""
import pytest
from dan.paths.env_name import env_name
from dan.zone.cmd_warm import cmd_warm


@pytest.mark.parametrize("zone", [None, "."])
def test_warm_fresh_tree_without_cargo_target(checkout, zone):
    if zone:
        checkout.ports.env[env_name("CODETEAM_ZONE")] = zone
    result = checkout.run(cmd_warm, "--from", str(checkout.root), "--target", "cargo-target")
    assert result.returncode == 0
    line, = result.stdout.splitlines()
    assert line.startswith("warm: nothing to clone")
    assert not checkout.files.exists(checkout.root / "cargo-target")
    assert not checkout.ports.proc.processes
