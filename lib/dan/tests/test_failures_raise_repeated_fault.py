# codechi:test zut
from pathlib import Path

import pytest

from dan.failures.format_fault_line import format_fault_line
from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.fault_record import FaultRecord


@pytest.mark.parametrize("seed,now,reason,recipients,expected", [
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/one", 0),
                  (10000, "ccjin", "1", "lock-wait", "/two", 0)),
                 10000, "lock-wait", ["Orc-Dan"], True, id="twice-in-window"),
    pytest.param(((6340, "ccdan", "1", "lock-wait", "/one", 0),
                  (10000, "ccdan", "1", "lock-wait", "/one", 0)),
                 10000, "lock-wait", [], False, id="sixty-one-minutes-apart"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/one", 0),
                  (10000, "ccdan", "1", "unreadable-record", "/one", 0)),
                 10000, "lock-wait", [], False, id="different-reasons"),
    pytest.param(((8800, "ccdan", "1", "lock-wait", "/one", 0),
                  (9400, "ccdan", "1", "lock-wait", "/one", 0),
                  (10000, "ccdan", "1", "lock-wait", "/one", 0)),
                 10000, "lock-wait", [], False, id="three-in-window"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/one", 0),
                  (10000, "ccdan", "1", "unreadable-record", "/one", 0)),
                 10000, "unreadable-record", [], False, id="other-reason-once"),
    pytest.param((), 10000, "lock-wait", [], False, id="missing-log"),
    pytest.param(((6400, "ccdan", "1", "lock-wait", "/one", 0),
                  (10000, "ccdan", "1", "lock-wait", "/one", 0)),
                 10000, "lock-wait", ["Orc-Dan"], True, id="inclusive-window-boundaries"),
    pytest.param(((10000, "ccdan", "1", "lock-wait", "/one", 0),
                  (10001, "ccdan", "1", "lock-wait", "/one", 0)),
                 10000, "lock-wait", [], False, id="future-record-excluded"),
])
def test_raise_repeated_fault(seed, now, reason, recipients, expected):
    clock = FakeClock(now)
    files = FakeFiles(clock=clock)
    log = Path("/h/.local/state/code-chi/tool-faults.log")
    for fields in seed:
        files.ensure_folder(log.parent)
        files.append(log, format_fault_line(FaultRecord(*fields)), mode=0o600, locked=True)
    sent = []
    result = raise_repeated_fault(files, clock, log, reason, "Orc-Dan", lambda recipient, body: sent.append((recipient, body)))
    assert result is expected
    assert [recipient for recipient, body in sent] == recipients
    assert all(reason in body for recipient, body in sent)
