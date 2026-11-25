import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.log_messages import log_messages


START = datetime(2026, 11, 18, 16, tzinfo=timezone.utc)
END = datetime(2026, 11, 18, 17, tzinfo=timezone.utc)
LOCAL = timezone(timedelta(hours=-6))
ORC = {"orc", "Orc-Example"}
DESIGNER = {"Designer-Example"}


def test_log_counts_distinct_lines_with_any_matching_recipient_and_skips_runtime():
    lines = [
        "2026-11-18 10:00 | Orc-Example | NOTE cli,Designer-Example | Design review",
        "2026-11-18 10:00 | Orc-Example | NOTE cli,Designer-Example | Design review",
        "2026-11-18 10:01 | Designer-Example | ANSWER cli,orc | Approved",
        "2026-11-18 10:02 | Orc-Example | RUNTIME Designer-Example | command",
        "2026-11-18 10:03 | Orc-Example | NOTE cli | Not to designer",
        "2026-11-18 10:04 | Other | NOTE Designer-Example | Not from orc",
        "not a channel log line",
    ]
    assert log_messages(lines, START, END, LOCAL, ORC, DESIGNER) == {"orc_to_designer": 1, "designer_to_orc": 1}


def test_log_uses_given_local_timezone_and_half_open_window():
    lines = [
        "2026-11-18 09:59 | Orc-Example | NOTE Designer-Example | Before",
        "2026-11-18 10:00 | Orc-Example | NOTE Designer-Example | Start",
        "2026-11-18 10:59 | Designer-Example | NOTE orc | Inside",
        "2026-11-18 11:00 | Designer-Example | NOTE orc | End",
        "not-a-date | Designer-Example | NOTE orc | Bad timestamp",
    ]
    assert log_messages(lines, START, END, LOCAL, ORC, DESIGNER) == {"orc_to_designer": 1, "designer_to_orc": 1}
