"""ZIT (the integration group): team_idle over land records written to a real folder, among them wo and queue records
that are not JSON objects or not decodable (a wo record counts as open work, a queue entry as no hold)."""
import pytest

from conftest import integration_module
from codeteam2.team_idle import team_idle

pytestmark = integration_module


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
            "TEAM IDLE WITH WORK:", id="good_hold_read_past_malformed_entry",
        ),
        pytest.param(
            [("queue/a.json", "null"),
             ("wo/squash.json", '{"wo": "squash", "zone": "eventlog", '
                                '"queued": "2026-11-15T04:39:00-06:00"}')],
            None, id="malformed_queue_entry_is_no_hold",
        ),
    ],
)
def test_team_idle_records(land_records, records, expected):
    land, write_record = land_records
    for path, text in records:
        write_record(path, text)
    now = 1_000_000.0
    line = team_idle({"Orc": "idle"}, {"Orc": {"state_since": now - 3700}}, now, land)
    assert line is None if expected is None else isinstance(line, str) and line.startswith(expected)
