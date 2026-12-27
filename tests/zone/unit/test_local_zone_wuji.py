from dataclasses import fields
from pathlib import Path

import pytest

from dan.paths.env_name import env_name
from dan.program.zone import LocalZone
from dan.zone.ports import ZoneContext


@pytest.mark.parametrize("manifest, expected", [
    pytest.param("[land]\nlock_wait_deadline_s = 7\n", 7, id="set"),
    pytest.param(None, 1800, id="unset"),
])
def test_local_zone_wuji(zone_ports, tmp_path, manifest, expected):
    if manifest is not None:
        path = tmp_path / "team.toml"
        zone_ports.files.write_text(path, manifest)
        zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(path)
    local = LocalZone(**{field.name: getattr(zone_ports, field.name) for field in fields(ZoneContext)})
    local.proc = zone_ports.proc
    assert local.wuji.fault_log == Path("/home/user/.local/state/code-chi/tool-faults.log")
    assert local.wuji.bound == expected
