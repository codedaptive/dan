# codechi:test zit
"""Broken runs never answer a retry. Recognize a signature even far from either end of the output."""
import json

import pytest
from dan.model.process import Result
from dan.zone.cmd_test_run import cmd_test
from dan.zone.record_path import record_path

SPACE = "No space left on device"
DATABASE = "error: unable to attach DB: database is locked Possibly there are two concurrent builds running in the same filesystem location."


ROWS = [
    ("device", SPACE.upper(), 1, "BROKEN", "out of space", SPACE.upper(), 1, 1),
    ("database", "Database Or Disk Is Full", 1, "BROKEN", "out of space", "Database Or Disk Is Full", 1, 1),
    ("space", "Out Of Space", 1, "BROKEN", "out of space", "Out Of Space", 1, 1),
    ("broken-rerun", SPACE, 1, "BROKEN", "out of space", SPACE, 2, 2),
    ("plain-fail", "boom", 1, "FAIL", None, "", 2, 1),
    ("refused-rerun", "REFUSED: x", 5, "REFUSED", None, "", 2, 2),
    ("early-line", SPACE + "\nfiller" * 200, 1, "BROKEN", "out of space", SPACE, 1, 1),
    ("success", "out of space", 0, "PASS", None, "", 1, 1),
    ("long-line", "0" * 300 + SPACE, 1, "BROKEN", "out of space", SPACE, 1, 1),
    ("dotted-i", "İ" * 300 + SPACE + "x" * 300, 1, "BROKEN", "out of space", SPACE, 1, 1),
    ("resolve", "xcodebuild: error: Could not resolve package dependencies:", 74, "BROKEN", "package resolution", "", 2, 2),
    ("builddb", DATABASE, 65, "BROKEN", "build database in use", "", 1, 1),
]


@pytest.mark.parametrize("key, line, code, result, label, text, runs, count", ROWS, ids=[row[0] for row in ROWS])
def test_record_faults(zone_ports, capsys, key, line, code, result, label, text, runs, count):
    p = zone_ports
    p.env = {}
    p.proc.programs["build"] = lambda call: (0, Result(code, (line + "\n").encode()))
    for _ in range(runs):
        assert cmd_test(["--cached", "--key", key, "--", "build"], ports=p) == code
        out = capsys.readouterr().out
    record = json.loads(p.files.read_text(record_path(p.cwd, key)))
    assert record["key"] == key
    assert record["result"] == result
    assert len(p.proc.processes) == count
    assert ("already recorded" in out) == (count < runs)
    if label:
        assert f"zone-test: BROKEN ({label})" in out
        assert record["reason"].startswith(label + ": ")
        assert text in record["reason"]
        assert len(record["reason"]) <= len(label) + 2 + 200
