"""Receipt or command selection for the job arguments emitted by zone.mk."""
import pytest
from dan.fakes.ccjin import Check
from dan.model.process import Result
from dan.testing.receipt_team import make_manifest
from dan.zone.cmd_jin_team import cmd_jin_team
from dan.zone.cmd_job_submit import cmd_job_submit


@pytest.mark.parametrize("jin,directory,override,group,expected_ids,manifest_style", [
    pytest.param(True, ".", False, "validation", ["v-one", "v-two"], "inline", id="jin-zone"),
    pytest.param(True, "zone", False, "validation", [], "inline", id="jin-non-zone"),
    pytest.param(True, "zone", True, "validation", [], "inline", id="jin-non-zone-stale-override"),
    pytest.param(False, "zone", False, "validation", [], "inline", id="no-jin"),
    pytest.param(True, ".", False, "unit", ["u-one"], "inline", id="jin-zone-unit"),
    pytest.param(True, ".", False, "integration", ["z-one"], "inline", id="jin-zone-integration"),
    pytest.param(True, "zone", False, "validation", [], "multiline", id="jin-multiline-root-files"),
    pytest.param(True, "zone", False, "validation", [], "tilde", id="jin-tilde-manifest"),
    pytest.param(False, "zone", True, "validation", [], "comment", id="no-jin-names-jin-toml-elsewhere"),
])
def test_zone_test_one_via_jin(checkout, jin, directory, override, group, expected_ids, manifest_style):
    p = checkout.ports
    checkout.write("jin.toml", "")
    checkout.write("zone/sub/a.py", "x = 1\n")
    checkout.write("team.toml", make_manifest(jin, manifest_style))
    p.env.update(CODETEAM_MANIFEST="~/team.toml" if manifest_style == "tilde" else str(p.cwd / "team.toml"),
                 HOME=str(p.cwd), CODETEAM_SESSION="zonetool", CODETEAM_OWNS="zone", GROUP=group,
                 CODETEAM_ZONE=".", CODETEAM_LEDGER_ROOT=str(p.cwd), CODETEAM_BUILDQ_TICKET="in-place",
                 CODETEAM_LANDING="1", ZONE_CHECK="0")
    selection = checkout.run(cmd_jin_team)
    assert selection.returncode == (0 if jin else 1)
    assert selection.stdout == ("jin-team\n" if jin else "")
    command = "touch stale-ran" if override else f"make --no-print-directory test-one DIR={directory}"
    if selection.returncode == 0:
        command = f"{p.root / 'bin/zone-tool'} test-one {directory}"

    def shell(call):
        assert call.argv == ("sh", "-c", command)
        checkout.write("stale-ran", "")
        return 0, Result(0)

    p.proc.programs["sh"] = shell
    p.jin.files = p.git.working(checkout.repo).files

    def valid(files):
        return files.get("zone/sub/a.py") == b"x = 1\n"

    for name, level in (("v-one", "validation"), ("v-two", "validation"), ("u-one", "unit"), ("z-one", "zone")):
        p.jin.declared[name] = Check(("zone",), valid, level, "test")
    inner = ("env", "CODETEAM_CCJIN_INNER=1", "PYTHONDONTWRITEBYTECODE=1",
             "CODETEAM_TEST_GROUP=validation", "sh", "-c", command)
    p.jin.commands[inner] = Check(("zone",), valid)
    result = checkout.run(cmd_job_submit, "--class", "dev", "--wait", "auto", "--key", f"one {directory}",
                          "--scope", directory, "--cached", "--single", "--", "sh", "-c", command)
    assert result.returncode == 0, result.stdout + result.stderr
    calls = p.jin.calls
    if jin and directory == ".":
        assert [call for call in calls if call[0] == "run"] == [["run", *expected_ids, "--json"]]
    assert p.files.exists(p.cwd / "stale-ran") is (not jin)
    if not jin:
        assert calls == []
    elif directory != ".":
        assert all("test-one DIR=" not in word for call in calls for word in call)
        command_calls = [call for call in calls if call[:3] == ["run", "--json", "--"]]
        assert len(command_calls) == 1
        assert command_calls[0][-2] == "-c"
        assert command_calls[0][-1].endswith(f"{p.root / 'bin/zone-tool'} test-one zone")
