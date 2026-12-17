# codechi:test zit
"""The configured checker receives the selected path and reports its diagnostic."""
import pytest
from dan.model.process import Result
from dan.zone.cmd_check import cmd_check


@pytest.mark.parametrize("directory,code", [("dirty", 1), ("clean", 0)])
def test_zone_check(checkout, directory, code):
    checkout.write(f"{directory}/x.rs", "LINT_ME" if code else "fine")
    def lint(call):
        assert call.argv == ("sh", "-c", 'lint "$@"', "zone-check", directory)
        path = directory + "/x.rs"
        problem = "LINT_ME" in checkout.read(path)
        return 0, Result(int(problem), f"warning: invalid\n --> {path}:1:1\n".encode() if problem else b"")
    checkout.ports.proc.programs["sh"] = lint
    checkout.ports.env["ZONE_CHECK_CMD"] = "lint"
    result = checkout.run(cmd_check, directory)
    assert result.returncode == code
    assert f"zone-check: {'FAILS' if code else 'clean'}" in result.stdout
    assert (f"--> {directory}/x.rs:1:1" in result.stdout) == bool(code)
