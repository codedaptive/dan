import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.store_messages import store_messages


START = datetime(2026, 11, 18, 16, tzinfo=timezone.utc)
END = datetime(2026, 11, 18, 17, tzinfo=timezone.utc)
ORC = {"orc", "Orc-Example"}
DESIGNER = {"Designer-Example"}


def test_store_counts_each_matching_target_row_and_excludes_runtime():
    rows = [
        {"ts": "2026-11-18T10:00:00-06:00", "sender": "Orc-Example", "target": "Designer-Example", "kind": "NOTE"},
        {"ts": "2026-11-18T10:00:00-06:00", "sender": "Orc-Example", "target": "cli", "kind": "NOTE"},
        {"ts": "2026-11-18T10:01:00-06:00", "sender": "Designer-Example", "target": "orc", "kind": "ANSWER"},
        {"ts": "2026-11-18T10:02:00-06:00", "sender": "Orc-Example", "target": "Designer-Example", "kind": "RUNTIME"},
        {"ts": "2026-11-18T10:03:00-06:00", "sender": "Other", "target": "Designer-Example", "kind": "NOTE"},
    ]
    assert store_messages(rows, START, END, ORC, DESIGNER) == {"orc_to_designer": 1, "designer_to_orc": 1}


def test_store_compares_offset_timestamps_in_half_open_utc_window():
    rows = [
        {"ts": "2026-11-18T09:59:59-06:00", "sender": "Orc-Example", "target": "Designer-Example", "kind": "NOTE"},
        {"ts": "2026-11-18T10:00:00-06:00", "sender": "Orc-Example", "target": "Designer-Example", "kind": "NOTE"},
        {"ts": "2026-11-18T10:59:59-06:00", "sender": "Designer-Example", "target": "orc", "kind": "NOTE"},
        {"ts": "2026-11-18T11:00:00-06:00", "sender": "Designer-Example", "target": "orc", "kind": "NOTE"},
        {"ts": "bad", "sender": "Designer-Example", "target": "orc", "kind": "NOTE"},
    ]
    assert store_messages(rows, START, END, ORC, DESIGNER) == {"orc_to_designer": 1, "designer_to_orc": 1}
