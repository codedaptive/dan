# codechi:test zut
import dataclasses

import pytest
from dan.buildq.runner.queue_toml import queue_toml
from dan.buildq.runner.slot_limits import SlotLimits


@pytest.mark.parametrize("content,expected", [
    pytest.param(None, (1200, 5400, 10800), id="missing-file"),
    pytest.param('slot_silence_minutes = 5\nslot_wall_minutes = 30\nslot_g7_wall_minutes = 60\n',
                 (300, 1800, 3600), id="all-set"),
    pytest.param('slot_silence_minutes = "x"\nslot_wall_minutes = 30\nslot_g7_wall_minutes = 60\n',
                 (1200, 1800, 3600), id="bad-silence"),
    pytest.param('slot_silence_minutes = 5\nslot_wall_minutes = 0\nslot_g7_wall_minutes = 60\n',
                 (300, 5400, 3600), id="bad-wall"),
    pytest.param('slot_silence_minutes = 5\nslot_wall_minutes = 30\nslot_g7_wall_minutes = "x"\n',
                 (300, 1800, 10800), id="bad-g7-wall"),
    pytest.param('slot_wall_minutes = [', (1200, 5400, 10800), id="bad-toml"),
    pytest.param('slot_silence_minutes = 5\nslot_wall_minutes = 30\n',
                 (300, 1800, 10800), id="missing-key"),
])
def test_slot_limits_load(ports, tmp_path, content, expected):
    path = tmp_path / "queue.toml"
    if content is not None:
        ports.files.write_atomic(path, content)
    limits = SlotLimits.from_table(queue_toml(ports, path))
    assert (limits.silence_s, limits.wall_s, limits.g7_wall_s) == expected
    with pytest.raises(dataclasses.FrozenInstanceError):
        limits.wall_s = 1
