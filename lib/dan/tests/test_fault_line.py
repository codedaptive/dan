# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.failures.tool_owner import tool_owner
from dan.model.fault_record import FaultRecord
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize("tool, version, reason, folder, detail, expected, identity", [
    pytest.param("ccjin", "2.3.1", "timeout", "/w/a", None, '{"time": "2025-12-06T05:46:40Z", "tool": "ccjin", "version": "2.3.1", "reason": "timeout", "folder": "/w/a", "minutes_lost": 2.5}\n', None, id="worked-example"),
    pytest.param("ccjin", "2.3.1", "timeout", "/w/a", "unlocked", '{"time": "2025-12-06T05:46:40Z", "tool": "ccjin", "version": "2.3.1", "reason": "timeout", "folder": "/w/a", "minutes_lost": 2.5, "detail": "unlocked"}\n', None, id="worked-example-detail"),
    pytest.param("ccjin", "2.3.1", "timeout", "/w/a", None, None, "sid-1", id="with-id"),
    pytest.param("ccjin", "2.3.1", "timeout", "a" * 500, None, None, None, id="500-kept"),
    pytest.param("ccjin", "2.3.1", "timeout", "a" * 100000 + "/tail", None, None, None, id="long-tail"),
    pytest.param("ccjin", "2.3.1", "timeout", "界" * 100000 + "/tail", None, None, None, id="long-unicode-tail"),
    pytest.param("h" + "x" * 5000 + "T", "界" + "😀" * 5000 + "T", "h" + "r" * 5000 + "T", "/w/a", None, None, None, id="long-tool-version-reason"),
    pytest.param("h" + "x" * 5000 + "T", "界" + "😀" * 5000 + "T", "h" + "界" * 5000 + "T", "a" * 100000 + "/tail", None, None, None, id="every-field-long"),
])
def test_format_fault_line(tool, version, reason, folder, detail, expected, identity):
    record = FaultRecord(1765000000.0, tool, version, reason, folder, 2.5, **({"id": identity} if identity else {}))
    line = format_fault_line(record) if detail is None else format_fault_line(record, detail=detail)
    assert len(line.encode("utf-8")) <= 2048
    assert line.endswith("\n") and line.count("\n") == 1
    if expected is not None:
        assert line == expected
    parsed = json.loads(line)
    assert set(parsed) == set(["time", "tool", "version", "reason", "folder", "minutes_lost"] +
                              (["detail"] if detail is not None else []) + (["id"] if identity else []))
    if identity:
        assert parsed["id"] == identity
        assert parse_fault_line(line).id == identity
        without_id = {key: value for key, value in parsed.items() if key != "id"}
        assert parse_fault_line(json.dumps(without_id)).id is None
        assert record == FaultRecord(1765000000.0, tool, version, reason, folder, 2.5)
        assert "id=" not in repr(record)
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


@pytest.mark.parametrize("home", [pytest.param("/home/fixture", id="string"), pytest.param(Path("/home/fixture"), id="path")])
def test_fault_log_path(home):
    assert fault_log_path(home) == Path("/home/fixture/.local/state/code-chi/tool-faults.log")


@pytest.mark.parametrize("tool, owner", [
    pytest.param("ccjin", "Jin", id="jin"), pytest.param("ccting", "Ting", id="ting"),
    pytest.param("cctao", "Tao", id="tao"), pytest.param("ccwuji", "Wuji", id="wuji"),
    pytest.param("ccxiu", "Xiu", id="xiu"), pytest.param("ccdan", "Dan", id="dan"),
    pytest.param("zone-tool", "zonetool", id="zone-tool"),
    pytest.param("ccdan slot", "buildq", id="slot"),
    pytest.param("ccdan mail-forward", "Dan", id="mail-forward"),
    pytest.param("cargo", None, id="unknown"),
])
def test_tool_owner(tool, owner):
    assert tool_owner(tool) == owner
