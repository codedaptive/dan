"""lane_hold_moved_owed checks only current, unheld, land-reviewed owed entries."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))

from lane_hold_moved_owed import lane_hold_moved_owed  # noqa: E402


def _current(entry):
    return "tip" in entry


def test_only_current_unheld_land_owed_entries_are_checked():
    queued = {
        Path("a"): {"tip": "t", "review": "land", "integration": "owed"},
        Path("held"): {"tip": "t", "review": "land", "integration": "owed", "hold": True},
        Path("pending"): {"tip": "t", "review": "pending", "integration": "owed"},
        Path("alone"): {"tip": "t", "review": "land"},
        Path("tipless"): {"review": "land", "integration": "owed"},
        Path("b"): {"tip": "t", "review": "land", "integration": "owed"},
    }
    seen = []
    lane_hold_moved_owed(queued, _current, lambda p, e: seen.append(p) or False)
    assert seen == [Path("a"), Path("b")]


def test_hold_marks_the_callers_entry():
    queued = {Path("a"): {"tip": "t", "review": "land", "integration": "owed"}}

    def hold(p, entry):
        entry["hold"] = True
        return True

    lane_hold_moved_owed(queued, _current, hold)
    assert queued[Path("a")]["hold"] is True
