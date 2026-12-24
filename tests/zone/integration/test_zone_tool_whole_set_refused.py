# codechi:test zit
import pytest
from dan.paths.env_name import env_name
from dan.zone.whole_set_refused import whole_set_refused


@pytest.mark.parametrize("folder,landing,group,target,expected", [
    pytest.param("request", False, "integration", ".", True, id="refused"),
    pytest.param("request", False, "validation", ".", True, id="validation-root"),
    pytest.param("request", True, "integration", ".", False, id="landing"),
    pytest.param("outside", False, "integration", ".", False, id="outside-request"),
    pytest.param("request", False, "unit", ".", False, id="unit"),
    pytest.param("request", False, "unit", "pkg", False, id="unit-folder"),
    pytest.param("request", False, "integration", "pkg", True, id="sub-folder"),
    pytest.param("request", False, "integration", "pkg/test_x.py", False, id="file-target"),
    pytest.param("request", False, "integration", "~/wo/team", True, id="home-root"),
    pytest.param("request", False, "integration", "~/wo/team/pkg", True, id="home-folder"),
    pytest.param("missing", False, "integration", ".", False, id="wo-no-record"),
    pytest.param("outside-record", False, "integration", ".", True, id="request-outside-wo"),
    pytest.param("zone", False, "integration", ".", False, id="wo-zone-record"),
    pytest.param("git-directory", False, "integration", ".", False, id="wo-git-directory"),
])
def test_whole_set_refused(zone_ports, tmp_path, capsys, folder, landing, group, target, expected):
    root = tmp_path / ("lane" if folder in ("outside", "outside-record") else "wo") / "team"
    zone_ports.files.ensure_folder(root / "pkg")
    zone_ports.files.write_atomic(root / "pkg" / "test_x.py", "")
    if folder in ("request", "outside-record", "zone"):
        gitdir = tmp_path / "gitdirs" / "team"
        zone_ports.files.ensure_folder(gitdir)
        zone_ports.files.write_atomic(root / ".git", f"gitdir: {gitdir}\n")
        kind = "zone" if folder == "zone" else "request"
        zone_ports.files.write_atomic(gitdir / "wuji-folder.json", f'{{"kind": "{kind}", "zone": "zonetool"}}')
    if folder == "git-directory":
        zone_ports.files.ensure_folder(root / ".git")
    zone_ports.env.pop(env_name("CODETEAM_LANDING"), None)
    zone_ports.env.pop("GROUP", None)
    zone_ports.env[env_name("CODETEAM_TEST_GROUP")] = group
    zone_ports.env["HOME"] = str(tmp_path)
    if landing:
        zone_ports.env[env_name("CODETEAM_LANDING")] = "1"

    assert whole_set_refused(root, target, ports=zone_ports) is expected
    stderr = capsys.readouterr().err
    if expected:
        assert stderr.startswith("REFUSED:") and len(stderr.splitlines()) == 1
    else:
        assert stderr == ""
