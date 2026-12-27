# codechi:test zut
from io import StringIO
from pathlib import Path

import pytest

from dan.failures.format_fault_line import format_fault_line
from dan.failures.log_unreadable_records import log_unreadable_records
from dan.failures.read_faults import read_faults
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.dan_version import dan_version
from dan.model.dirty_scan import DirtyScan
from dan.model.fault_record import FaultRecord

LOG = Path("/h/.local/state/code-chi/tool-faults.log")
RECORDS = Path("/t/land/wo")


def _line(folder: str, time: float = 1765000000.0) -> FaultRecord:
    return FaultRecord(time, "ccdan", dan_version(), "unreadable-record", folder, 0.0)


@pytest.mark.parametrize("unreadable,seed,written,log", [
    pytest.param((), (), (), [], id="none"),
    pytest.param(("a.json", "agent-b.landed.json"), (), (
        _line("/t/land/wo/a.json"), _line("/t/land/wo/agent-b.landed.json")), [
        _line("/t/land/wo/a.json"), _line("/t/land/wo/agent-b.landed.json")], id="one-line-each"),
    pytest.param(("a.json", "c.retired.json"), (_line("/t/land/wo/a.json", 1764990000.0),),
        (_line("/t/land/wo/c.retired.json"),), [
        _line("/t/land/wo/a.json", 1764990000.0), _line("/t/land/wo/c.retired.json")], id="already-named"),
    pytest.param(("a.json",), (FaultRecord(1764990000.0, "ccdan", "unknown", "unreadable-record", "/t/land/wo/a.json", 0.0),),
        (), [FaultRecord(1764990000.0, "ccdan", "unknown", "unreadable-record", "/t/land/wo/a.json", 0.0)],
        id="already-named-unknown-version"),
    pytest.param(("a.json",), (FaultRecord(1764990000.0, "ccdan", "unknown", "lock-wait", "/t/land/wo/a.json", 0.0),),
        (_line("/t/land/wo/a.json"),), [
        FaultRecord(1764990000.0, "ccdan", "unknown", "lock-wait", "/t/land/wo/a.json", 0.0),
        _line("/t/land/wo/a.json")], id="other-reason-same-folder"),
])
def test_log_unreadable_records(unreadable, seed, written, log):
    clock = FakeClock(1765000000.0)
    files = FakeFiles(clock=clock)
    for record in seed:
        files.ensure_folder(LOG.parent)
        files.append(LOG, format_fault_line(record), mode=0o600, locked=True)
    assert log_unreadable_records(files, clock, LOG, RECORDS, DirtyScan((), unreadable)) == written
    assert read_faults(files, LOG, 0, float("inf")) == log


def test_log_unreadable_records_unwritable_stderr(capsys):
    clock = FakeClock(1765000000.0)
    files = FakeFiles(clock=clock)
    files.ensure_folder(LOG.parent)
    files.read_only.add(LOG.parent)
    stderr = StringIO()
    assert log_unreadable_records(files, clock, LOG, RECORDS, DirtyScan((), ("a.json",)), stderr=stderr) == ()
    assert stderr.getvalue().startswith("Could not write the fault log ")
    assert stderr.getvalue().endswith("\n")
    assert stderr.getvalue().count("\n") == 1
    assert capsys.readouterr().err == ""
