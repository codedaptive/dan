import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_exited_idle_lanes_selects_sorted_flagged_absent_and_missing():
    from codeteam2.exited_idle_lanes import exited_idle_lanes
    state = {"z": {"clean_on_exit": True}, "a": {"clean_on_exit": 1},
             "b": {"clean_on_exit": True}, "c": {"clean_on_exit": False}, "d": {}}
    assert exited_idle_lanes({"z": "absent", "b": "idle", "c": "absent", "d": "absent"}, state) == ["a", "z"]
