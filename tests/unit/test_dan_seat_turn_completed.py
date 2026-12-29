# codechi:test zut
from datetime import datetime, timezone

import pytest

from dan.seat.turn_completed import turn_completed


SINCE = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
STALE_START = b'{"timestamp":"2026-01-01T09:59:59Z","type":"event_msg","payload":{"type":"task_started"}}\n'
BOUNDARY_START = b'{"timestamp":"2026-01-01T10:00:00Z","type":"event_msg","payload":{"type":"task_started"}}\n'
FIRST_END = b'{"timestamp":"2026-01-01T10:00:01Z","type":"event_msg","payload":{"type":"task_complete"}}\n'
LATER_START = b'{"timestamp":"2026-01-01T10:00:02Z","type":"event_msg","payload":{"type":"task_started"}}\n'
LATER_END = b'{"timestamp":"2026-01-01T10:00:03Z","type":"event_msg","payload":{"type":"task_complete"}}\n'
ABORT = b'{"timestamp":"2026-01-01T10:00:01Z","type":"event_msg","payload":{"type":"turn_aborted"}}\n'
LATER_ABORT = b'{"timestamp":"2026-01-01T10:00:03Z","type":"event_msg","payload":{"type":"turn_aborted"}}\n'
INTERRUPTED = b'{"timestamp":"2026-01-01T10:00:01Z","type":"event_msg","payload":{"type":"turn_aborted","reason":"interrupted"}}\n'


@pytest.mark.parametrize(
    ("transcript", "since", "expected"),
    [
        pytest.param(BOUNDARY_START + FIRST_END, SINCE, "completed", id="start-at-since"),
        pytest.param(STALE_START + FIRST_END + LATER_START + LATER_ABORT, SINCE, "aborted", id="skip-start-one-second-before"),
        pytest.param(STALE_START + FIRST_END, SINCE, "none", id="prior-completed-only"),
        pytest.param(BOUNDARY_START, SINCE, "none", id="incomplete"),
        pytest.param(BOUNDARY_START + ABORT + LATER_START + LATER_END, SINCE, "aborted", id="abort-before-later-success"),
        pytest.param(BOUNDARY_START + INTERRUPTED, SINCE, "aborted", id="interrupted"),
        pytest.param(LATER_START + LATER_END, SINCE, "completed", id="normal-completion"),
        pytest.param(b"", SINCE, "none", id="empty"),
        pytest.param(b"not json\n{garbled\n", SINCE, "none", id="garbled"),
        pytest.param(b"", datetime(2026, 1, 1, 10, 0, 0), ValueError, id="naive-since"),
    ],
)
def test_turn_completed(transcript, since, expected):
    if expected is ValueError:
        with pytest.raises(ValueError):
            turn_completed(transcript, since=since)
    else:
        assert turn_completed(transcript, since=since) == expected
