# codechi:test zit
import pytest
from dan.paths.env_name import env_name
from dan.zone.submit_exit import submit_exit


@pytest.mark.parametrize("code,state,job_exit,ccjin,expected", [
    pytest.param(0, "done", 0, False, 0, id="done-exit-0"),
    pytest.param(0, "done", 1, False, 1, id="done-exit-1"),
    pytest.param(0, "done", 2, False, 1, id="done-exit-2"),
    pytest.param(3, "broken", 8, True, 3, id="broken-no-checks-ccjin"),
    pytest.param(3, "broken", 8, False, 3, id="broken-exit-8-other"),
    pytest.param(3, "broken", 2, True, 3, id="broken-no-verdict-ccjin"),
    pytest.param(4, "queued", None, False, 4, id="waiting"),
])
def test_submit_exit(zone_ports, tmp_path, code, state, job_exit, ccjin, expected):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    environ = {env_name("CODETEAM_MANIFEST"): str(manifest)} if ccjin else {}
    assert submit_exit(code, {"ticket": "T", "state": state, "exit": job_exit}, environ, ports=zone_ports) == expected
