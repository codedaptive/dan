# codechi:test zit
import json
from pathlib import Path

import pytest

from dan.landing.checks.command import tool_check
from dan.landing.folders.checks import carry_tool_check
from test_landing_sets_held import make_held_set_case


@pytest.mark.parametrize("case,expected", [
    pytest.param("zone-moved-same-file", True, id="zone-moved-same-file"),
    pytest.param("own-change-differs", False, id="own-change-differs"),
])
def test_carry_tool_check_own_patch(tmp_path, monkeypatch, case, expected):
    ports, team, git, _, app, _, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "lone_shared", Path(__file__).resolve().parents[3] / "bin")
    team.m["land"]["check_command"] = ["sh", "-c", "printf '{\"exit\":0,\"findings\":[]}'"]
    assert tool_check(ports, team, app, wo, []) == 0
    record = team.dir / "checks/OTHER.jsonl"
    original = json.loads(record.read_text().splitlines()[0])
    if expected:
        zone = tmp_path / "zwt/app"
        (zone / "shared").write_text("inserted\n" + (zone / "shared").read_text())
        git(zone, "add", "shared")
        git(zone, "commit", "-m", "zone move")
        git(app, "rebase", "zone/app")
    else:
        (app / "shared").write_text((app / "shared").read_text().replace("app change\n", "different change\n"))
        git(app, "add", "shared")
        git(app, "commit", "--amend", "--no-edit")
    assert carry_tool_check(ports, team, team.wo(wo), original) is expected
    rows = [json.loads(line) for line in record.read_text().splitlines()]
    assert original.get("own_patch")
    if expected:
        assert len(rows) == 2
        assert rows[1]["carried_from"] == original["tree"]
        assert rows[1]["own_patch"] == original["own_patch"]
        assert rows[1]["own_diff"] == original["own_diff"]
    else:
        assert len(rows) == 1
