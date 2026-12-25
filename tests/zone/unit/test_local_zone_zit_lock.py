import json
from dataclasses import fields

import pytest
from dan.model.errors import JjError
from dan.model.process import Result
from dan.paths.wuji import GIT
from dan.program.zone import LocalZone
from dan.zone.ports import ZoneContext


@pytest.mark.parametrize("record, expected", [
    pytest.param({"kind": "zone"}, "refused", id="zone-without-zone"),
    pytest.param({"kind": "zone", "zone": "z"}, "z", id="zone-named"),
    pytest.param({"kind": "request"}, None, id="request-without-zone"),
    pytest.param(None, None, id="no-record"),
])
def test_local_zone_zit_lock(tmp_path, zone_ports, monkeypatch, record, expected):
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    root = tmp_path / "worktree"
    gitdir = tmp_path / "gitdir"
    zone_ports.files.ensure_folder(root)
    zone_ports.files.ensure_folder(gitdir)
    zone_ports.files.write_text(root / ".git", f"gitdir: {gitdir}\n")
    if record is not None:
        zone_ports.files.write_text(gitdir / "wuji-folder.json", json.dumps(record))
    zone_ports.proc.programs[GIT] = lambda call: (0, Result(0, f"{gitdir}\n".encode()))
    local = LocalZone(**{field.name: getattr(zone_ports, field.name) for field in fields(ZoneContext)})
    local.proc = zone_ports.proc
    if expected == "refused":
        with pytest.raises(JjError) as error:
            local.zit_lock(root)
        assert str(error.value) == f"{root} is a zone folder whose Wuji record names no zone; nothing removed"
    elif expected is None:
        assert local.zit_lock(root) is None
    else:
        zone, path = local.zit_lock(root)
        assert zone == "z"
        assert path.name == "codeteam-zit-zone%2Fz.lock"
