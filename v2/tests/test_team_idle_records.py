# codechi:test rit
"""team_idle over in-memory land records, among them wo records
that are not JSON objects or not decodable, which count as open work, and held queue entries, which do not."""
from pathlib import Path

import pytest
from dan.patrol.team_idle import team_idle


@pytest.mark.parametrize(
    "records, expected",
    [
        pytest.param(
            [("wo/a.json", "{")], "TEAM IDLE WITH WORK:",
            id="bad_json_wo_record_is_open_work",
        ),
        pytest.param(
            [("wo/a.json", "[]")], "TEAM IDLE WITH WORK:",
            id="non_object_wo_record_is_open_work",
        ),
        pytest.param(
            [("wo/a.json", b"\xff\xfe{")], "TEAM IDLE WITH WORK:",
            id="undecodable_wo_record_is_open_work",
        ),
        pytest.param(
            [("queue/a-bad.json", "null"),
             ("queue/b-good.json", '{"wo": "squash", "hold": true}'),
             ("wo/squash.json", '{"wo": "squash", "zone": "eventlog", '
                                '"queued": "2026-11-15T04:39:00-06:00"}')],
            None, id="held_queue_past_malformed_entry_is_not_work",
        ),
    ],
)
def test_team_idle_records(patrol_inputs, records, expected):
    land = Path("/land")
    ports = patrol_inputs(land / "wo", land / "queue")
    for path, text in records:
        ports.files.write_atomic(land / path, text)
    now = 1_000_000.0
    line = team_idle(ports.files, {"Orc": "idle"}, {"Orc": {"state_since": now - 3700}}, now, land)
    assert line is None if expected is None else isinstance(line, str) and line.startswith(expected)
