# codechi:test rit
import pytest
from dan.team.constants import CT_HOME
from dan.testing import scheduler as loop

from loop_support import FakeTeam, make_runtime

MANIFEST = str(CT_HOME / "teams" / "fake.toml")
T = 10 ** 6
HOUR = 3600


def job(tmp_path, manifest, mirror):
    team = FakeTeam(tmp_path, [])
    team.mirror, team.manifest = mirror, manifest
    rt = make_runtime(team, log=lambda _: None, herdr=object(), store=object(), transport=object())
    loop.repository(tmp_path).set_config(str(tmp_path), "remote.origin.url", "/mirror")
    started = []
    loop.capture_job(rt.ports.proc, "/bin/sh", started)
    return rt, started


@pytest.mark.parametrize("manifest, mirror, times, count", [
    pytest.param(MANIFEST, True, (T,), 1, id="sweeps-and-pushes-nothing"),
    pytest.param(MANIFEST, True, (T, T + 900, T + HOUR - 1, T + HOUR), 2, id="hourly"),
    pytest.param(None, True, (T,), 0, id="no-manifest"),
    pytest.param(MANIFEST, None, (T,), 0, id="no-mirror"),
])
def test_backup_sweep(tmp_path, manifest, mirror, times, count):
    rt, started = job(tmp_path, manifest, mirror)
    st = {}
    for now in times:
        rt.backup(st, now)
    assert len(started) == count
    for invocation in started:
        assert invocation.argv == ("/bin/sh", "-c", rt.ports.mirror_script, "backup")
        assert invocation.new_session
        assert invocation.env["CT_V1"] == str(CT_HOME / "bin" / "codeteam")
        assert invocation.env["CT_MANIFEST"] == manifest
        assert "CT_REMOTE" not in invocation.env
