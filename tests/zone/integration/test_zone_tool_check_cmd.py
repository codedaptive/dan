# codechi:test zit
"""Cross checks go through the slot wrapper and carry toolchain identity."""
import shlex
import pytest
from dan.model.process import Result
from dan.zone.check_command import check_command


@pytest.mark.parametrize("target", ["x86_64-unknown-linux-gnu", "x'y"])
def test_target_check_identity(zone_ports, tmp_path, target):
    def version(call):
        assert call.argv == ("rustc", "-vV") and call.cwd == str(tmp_path)
        return 0, Result(0, b"rustc 1.88")
    zone_ports.proc.programs["rustc"] = version
    zone_ports.env["ZONE_CHECK_CMD"] = "native"
    argv, shown, identity = check_command(tmp_path, "crates/x", "crates/x", target, None, ports=zone_ports)
    assert argv == [str(tmp_path / "bin/cargo"), "check", "--manifest-path", "crates/x/Cargo.toml",
                    "--all-targets", "--target", target]
    assert shlex.split(shown) == argv
    assert identity == shown + "\nrustc 1.88"
