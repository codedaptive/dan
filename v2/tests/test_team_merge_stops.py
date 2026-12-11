"""Unit tests for merging concurrent stop records."""
import pytest

from codeteam2.team.keep_disk_writes import keep_disk_writes
from codeteam2.team.merge_stops import merge_stops


class TestMergeStops:
    @pytest.mark.parametrize("base,state,disk,expected", [
        pytest.param(
            {"stopping_at": 100.0, "exit_confirmed": False, "stop_reason": "asked"},
            {"stopping_at": 100.0, "exit_confirmed": True, "stop_reason": "asked"},
            {"stopping_at": 200.0, "exit_confirmed": False, "stop_reason": "sleep"},
            {"stopping_at": 200.0, "exit_confirmed": False, "stop_reason": "sleep"},
            id="later disk stop",
        ),
        pytest.param(
            {"stopping_at": 100.0, "exit_confirmed": False, "stop_reason": "asked"},
            {"stopping_at": 200.0, "exit_confirmed": False, "stop_reason": "sleep"},
            {"stopping_at": 100.0, "exit_confirmed": True, "stop_reason": "asked"},
            {"stopping_at": 200.0, "exit_confirmed": False, "stop_reason": "sleep"},
            id="later saver stop",
        ),
        pytest.param(
            {"awaiting_turn": True, "last_mids": [5], "status": "idle"},
            {"awaiting_turn": True, "last_mids": [5], "status": "working"},
            {"awaiting_turn": False, "last_mids": [], "status": "idle"},
            {"awaiting_turn": False, "last_mids": [], "status": "working"},
            id="non-stop disk fields",
        ),
        pytest.param(
            {"stopping_at": 100.0, "exit_confirmed": False, "stop_reason": "asked"},
            {"stopping_at": 100.0, "exit_confirmed": False, "stop_reason": "asked"},
            {"stopping_at": None, "exit_confirmed": False, "stop_reason": None},
            {"stopping_at": None, "exit_confirmed": False, "stop_reason": None},
            id="start clears the stop",
        ),
    ])
    def test_stop_records_move_whole(self, base, state, disk, expected):
        st = {"a": state}
        base = {"a": base}
        disk = {"a": disk}
        keep_disk_writes(st, base, disk)
        merge_stops(st, base, disk)
        assert st["a"] == expected
