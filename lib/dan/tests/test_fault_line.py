# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.failures.read_faults import read_faults
from dan.failures.refuse_v54 import refuse_v54
from dan.failures.tool_owner import tool_owner
from dan.failures.v54_refused import V54Refused
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.dan_version import dan_version
from dan.model.fault_record import FaultRecord
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize("tool, version, reason, folder, detail, expected", [
    pytest.param("ccjin", "2.3.1", "timeout", "/w/a", None, '{"time": "2025-12-06T05:46:40Z", "tool": "ccjin", "version": "2.3.1", "reason": "timeout", "folder": "/w/a", "minutes_lost": 2.5}\n', id="worked-example"),
    pytest.param("ccjin", "2.3.1", "timeout", "/w/a", "unlocked", '{"time": "2025-12-06T05:46:40Z", "tool": "ccjin", "version": "2.3.1", "reason": "timeout", "folder": "/w/a", "minutes_lost": 2.5, "detail": "unlocked"}\n', id="worked-example-detail"),
    pytest.param("ccjin", "2.3.1", "timeout", "a" * 500, None, None, id="500-kept"),
    pytest.param("ccjin", "2.3.1", "timeout", "a" * 100000 + "/tail", None, None, id="long-tail"),
    pytest.param("ccjin", "2.3.1", "timeout", "界" * 100000 + "/tail", None, None, id="long-unicode-tail"),
    pytest.param("h" + "x" * 5000 + "T", "界" + "😀" * 5000 + "T", "h" + "r" * 5000 + "T", "/w/a", None, None, id="long-tool-version-reason"),
    pytest.param("h" + "x" * 5000 + "T", "界" + "😀" * 5000 + "T", "h" + "界" * 5000 + "T", "a" * 100000 + "/tail", None, None, id="every-field-long"),
])
def test_format_fault_line(tool, version, reason, folder, detail, expected):
    record = FaultRecord(1765000000.0, tool, version, reason, folder, 2.5)
    line = format_fault_line(record) if detail is None else format_fault_line(record, detail=detail)
    assert len(line.encode("utf-8")) <= 2048
    assert line.endswith("\n") and line.count("\n") == 1
    if expected is not None:
        assert line == expected
    parsed = json.loads(line)
    assert list(parsed) == ["time", "tool", "version", "reason", "folder", "minutes_lost"] + (
        ["detail"] if detail is not None else []
    )
    if detail is not None:
        assert parsed["detail"] == detail
    for key, given in (("tool", tool), ("version", version), ("reason", reason)):
        assert given.startswith(parsed[key]) and parsed[key]
        assert len(json.dumps(parsed[key])) <= 256
        if len(given) > 100:
            assert not parsed[key].endswith("T") and len(json.dumps(parsed[key])) > 240
    assert folder.endswith(parsed["folder"]) and parsed["folder"]
    if len(folder) <= 500:
        assert parsed["folder"] == folder
    else:
        assert len(json.dumps(parsed["folder"])) > 1000


@pytest.mark.parametrize("line, record", [
    pytest.param(None, FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5), id="roundtrip"),
    pytest.param(None, FaultRecord(1765000001.0, "ccwuji", "1", "error", "/雪/é", 0.0), id="unicode-zero"),
    pytest.param(None, FaultRecord(0.0, "tool", "v", "failed", "/b", 3), id="integer-minutes"),
    pytest.param("", None, id="blank"),
    pytest.param("not json", None, id="garbage"),
    pytest.param("[]", None, id="not-object"),
    pytest.param('{"time":"2025-12-06T05:46:40Z","version":"v","reason":"r","folder":"/a","minutes_lost":1}', None, id="missing-key"),
    pytest.param('{"time":"2025-12-06T05:46:40+01:00","tool":"t","version":"v","reason":"r","folder":"/a","minutes_lost":1}', None, id="offset-time"),
    pytest.param('{"time":"yesterday","tool":"t","version":"v","reason":"r","folder":"/a","minutes_lost":1}', None, id="invalid-time"),
    pytest.param('{"time":"2025-12-06T05:46:40Z","tool":"t","version":"v","reason":"r","folder":"/a","minutes_lost":"1"}', None, id="string-minutes"),
    pytest.param('{"time":"2025-12-06T05:46:40Z","tool":"t","version":"v","reason":"r","folder":"/a","minutes_lost":true}', None, id="bool-minutes"),
    pytest.param('{"time":"2025-12-06T05:46:40Z","tool":1,"version":"v","reason":"r","folder":"/a","minutes_lost":1}', None, id="non-string-tool"),
])
def test_parse_fault_line(line, record):
    assert parse_fault_line(format_fault_line(record) if record is not None else line) == record


@pytest.mark.parametrize("home", [pytest.param("/Users/x", id="string"), pytest.param(Path("/Users/x"), id="path")])
def test_fault_log_path(home):
    assert fault_log_path(home) == Path("/Users/x/.local/state/code-chi/tool-faults.log")


@pytest.mark.parametrize("tool, owner", [
    pytest.param("ccjin", "Jin", id="jin"), pytest.param("ccting", "Ting", id="ting"),
    pytest.param("cctao", "Tao", id="tao"), pytest.param("ccwuji", "Wuji", id="wuji"),
    pytest.param("ccxiu", "Xiu", id="xiu"), pytest.param("ccdan", "Dan", id="dan"),
    pytest.param("zone-tool", "zonetool", id="zone-tool"),
    pytest.param("ccdan slot", "buildq", id="slot"),
    pytest.param("cargo", None, id="unknown"),
])
def test_tool_owner(tool, owner):
    assert tool_owner(tool) == owner


def test_refuse_v54():
    clock = FakeClock(1765000000.0)
    files = FakeFiles(clock=clock)
    log = Path("/home/user/.local/state/code-chi/tool-faults.log")
    line = "v5.4 landing no longer exists; remove v55 = false"
    with pytest.raises(V54Refused) as refused:
        refuse_v54(files, clock, log, "ccdan", Path("/t/teams/x.toml"), line)
    assert (refused.value.code, refused.value.line) == (5, line)
    assert read_faults(files, log, 0, float("inf")) == [
        FaultRecord(1765000000.0, "ccdan", dan_version(), "v54-refused", "/t/teams/x.toml", 0.0)]
