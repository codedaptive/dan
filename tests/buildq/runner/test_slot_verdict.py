# codechi:test zut
import dataclasses

import pytest
from dan.buildq.runner.slot_limits import SlotLimits
from dan.buildq.runner.slot_verdict import slot_verdict


@pytest.mark.parametrize("alive,silent,ran,expected", [
    pytest.param(True, 10, 100, "keep", id="live-recent"),
    pytest.param(False, 10, 100, "keep", id="no-child-recent"),
    pytest.param(True, 1200, 1200, "fault", id="live-silent"),
    pytest.param(False, 1200, 1200, "reap", id="no-child-silent"),
    pytest.param(False, 1199, 1200, "keep", id="no-child-before-silence"),
    pytest.param(True, 0, 5400, "end", id="live-at-wall"),
    pytest.param(False, 1200, 5400, "end", id="silent-at-wall"),
])
def test_slot_verdict(alive, silent, ran, expected):
    assert slot_verdict(alive, silent, ran, 1200, 5400) == expected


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
    limits = SlotLimits.load(ports, path)
    assert (limits.silence_s, limits.wall_s, limits.g7_wall_s) == expected
    with pytest.raises(dataclasses.FrozenInstanceError):
        limits.wall_s = 1
