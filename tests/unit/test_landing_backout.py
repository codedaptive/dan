# codechi:test zit
from types import SimpleNamespace

import pytest

from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE
from dan.landing.landing.backout import cmd_back_out
from dan.testing.check_marker import check_marker


@pytest.mark.parametrize("state,exit_code", [("live", 5), ("dead", None), ("reused", None), ("legacy", None)])
def test_back_out_refused_only_by_live_g7(landing_case, state, exit_code):
    ports, team = landing_case
    team.m["land"] = {"enabled": True, "seed_index": False}
    ports.files.ensure_folder(team.repo / ".git")
    ports.files.ensure_folder(team.root / INTEGRATION_FOLDER)
    team.save_record(team.dir / "ccwuji-setup.json", {})
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": "base"}})
    ports.history.reset_integration = lambda *args: "base"
    path = team.dir / LANDING_FILE
    marker = check_marker(ports, "live" if state == "reused" else state)
    if state == "reused":
        marker["g7_birth"] = "other-birth"
    team.save_record(path, {"batch": [{"change_id": "A"}], "base": "base", **marker})
    code = None
    try:
        cmd_back_out(ports, team, SimpleNamespace(hold=[], because=[]))
    except SystemExit as exc:
        code = exc.code
    assert code == exit_code
    assert ports.files.exists(path) is (state == "live")
