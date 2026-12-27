# codechi:test zit
import json
from dataclasses import replace

import pytest

from dan.adapters.files import LocalFiles
from dan.team.team import Team
from loop_support import INSTALL_YES, make_runtime


@pytest.mark.parametrize(
    "manifest, content, expected_start, log_token",
    [
        pytest.param({"land": {"enabled": True}}, b"@../../outside.md\n", True,
                     "../../outside.md", id="outside-import"),
        pytest.param({"land": {"enabled": True}}, b"@\xff\xfe\n", False,
                     "not made", id="unreadable-director-file"),
        pytest.param({"land": {"enabled": True}, "trust": False}, b"@../../outside.md\n", True,
                     "../../outside.md", id="trust-false-outside-import"),
    ],
)
def test_start_director_include_check(
        tmp_path, team_inputs, manifest, content, expected_start, log_token):
    config = tmp_path / "claude.json"
    manifest, settings, ports = team_inputs(
        tmp_path, config=config, record=INSTALL_YES, manifest=manifest, env={"HOME": str(tmp_path)},
        assistants={"Director-Test": {"agent": "director", "tier": "integration"}},
    )
    files = LocalFiles()
    ports.seats.files = files
    ports = replace(ports, files=files)
    files.ensure_folder(ports.seats.data.home)
    files.write_text(ports.seats.data.home / "team.json", '{"lanes": {}}')
    team = Team(manifest, settings, ports)
    seat = team.session("Director-Test")
    seat.cwd.mkdir(parents=True)
    (seat.cwd / "CLAUDE.md").write_bytes(content)
    (seat.cwd.parent.parent / "outside.md").write_text("outside rules\n")
    config.write_text(json.dumps({"projects": {str(seat.cwd): {
        "hasTrustDialogAccepted": True, "hasClaudeMdExternalIncludesApproved": True,
    }}}))
    logs = []
    rt = make_runtime(team, log=logs.append)
    rt.files = files
    rt.ports = replace(rt.ports, files=files)

    assert rt.start(seat, team.load_state()) is expected_start
    if expected_start:
        project = json.loads(config.read_text())["projects"][str(seat.cwd)]
        assert project["hasTrustDialogAccepted"] is True
        assert "hasClaudeMdExternalIncludesApproved" not in project
    else:
        assert rt.terminals.list() == []
    assert any(seat.display in line and log_token in line for line in logs)
