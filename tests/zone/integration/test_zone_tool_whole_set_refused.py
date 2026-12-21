# codechi:test zit
import pytest
from dan.zone.whole_set_refused import whole_set_refused


@pytest.mark.parametrize("request_folder,landing,group,target,expected", [
    pytest.param(True, False, "integration", ".", True, id="refused"),
    pytest.param(True, False, "validation", ".", True, id="validation-root"),
    pytest.param(True, True, "integration", ".", False, id="landing"),
    pytest.param(False, False, "integration", ".", False, id="outside-request"),
    pytest.param(True, False, "unit", ".", False, id="unit"),
    pytest.param(True, False, "unit", "pkg", False, id="unit-folder"),
    pytest.param(True, False, "integration", "pkg", True, id="sub-folder"),
    pytest.param(True, False, "integration", "pkg/test_x.py", False, id="file-target"),
    pytest.param(True, False, "integration", "~/wo/team", True, id="home-root"),
    pytest.param(True, False, "integration", "~/wo/team/pkg", True, id="home-folder"),
])
def test_whole_set_refused(zone_ports, tmp_path, capsys, request_folder, landing, group, target, expected):
    root = tmp_path / ("wo" if request_folder else "lane") / "team"
    zone_ports.files.ensure_folder(root / "pkg")
    zone_ports.files.write_atomic(root / "pkg" / "test_x.py", "")
    zone_ports.env.pop("CODETEAM_LANDING", None)
    zone_ports.env.pop("GROUP", None)
    zone_ports.env["CODETEAM_TEST_GROUP"] = group
    zone_ports.env["HOME"] = str(tmp_path)
    if landing:
        zone_ports.env["CODETEAM_LANDING"] = "1"

    assert whole_set_refused(root, target, ports=zone_ports) is expected
    stderr = capsys.readouterr().err
    if expected:
        assert stderr.startswith("REFUSED:") and len(stderr.splitlines()) == 1
    else:
        assert stderr == ""
