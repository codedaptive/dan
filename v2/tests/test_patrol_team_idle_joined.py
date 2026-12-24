# codechi:test zut
import json

import pytest
from dan.patrol.team_idle import team_idle


@pytest.mark.parametrize("joined,expected", [
    pytest.param(True, None, id="joined"),
    pytest.param(False, "TEAM IDLE WITH WORK:", id="not-joined"),
])
def test_team_idle_joined(patrol_inputs, tmp_path, joined, expected):
    ports = patrol_inputs(tmp_path)
    land = tmp_path / "land"
    ports.files.ensure_folder(land / "wo")
    record = {"wo": "repair", "zone": "alpha"}
    if joined:
        record["joined"] = "2026-12-12T08:00:00Z"
    ports.files.write_text(land / "wo" / "repair.json", json.dumps(record))
    line = team_idle(ports.files, {"orc": "idle"}, {"orc": {"worked_at": 1_799_992_800}}, 1_800_000_000, land)
    assert (line.split(" no session")[0] if line else None) == expected
