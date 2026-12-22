# codechi:test zit
from collections import Counter

import pytest

from dan.failures.append_fault import append_fault
from dan.failures.parse_fault_line import parse_fault_line
from dan.failures.read_faults import read_faults
from dan.model.fault_record import FaultRecord


def test_append_fault_round_trip(fault_log):
    files, clock, path = fault_log.files, fault_log.clock, fault_log.path
    clock.sleep(0.75)
    first = append_fault(files, clock, path, tool="ccjin", version="2.3.1", reason="timeout",
                         folder="/w/a", minutes_lost=2.5)
    clock.sleep(60)
    second = append_fault(files, clock, path, tool="ccwuji", version="1.0", reason="error",
                          folder="/w/b", minutes_lost=0.0)
    long = append_fault(files, clock, path, tool="h" + "x" * 500 + "T", version="2.3.1", reason="timeout",
                        folder="f" * 3000 + "/end", minutes_lost=1.0)
    assert first == FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5)
    assert second == FaultRecord(1765000060.0, "ccwuji", "1.0", "error", "/w/b", 0.0)
    assert long.folder.endswith("/end") and len(long.folder) < 2048
    assert read_faults(files, path, 1764999999, 1765003601) == [first, second, long]


@pytest.mark.parametrize("start, end, expected", [
    pytest.param(1765000060, 1765003600, [FaultRecord(1765000060.0, "ccjin", "2.3.1", "timeout", "/w/b", 2.5)], id="middle"),
    pytest.param(1765000000, 1765000060, [FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5)], id="first"),
])
def test_read_faults_window(fault_log, start, end, expected):
    files, clock, path = fault_log.files, fault_log.clock, fault_log.path
    for folder, delay in [("/w/a", 60), ("/w/b", 3540), ("/w/c", 0)]:
        append_fault(files, clock, path, tool="ccjin", version="2.3.1", reason="timeout",
                     folder=folder, minutes_lost=2.5)
        clock.sleep(delay)
    assert read_faults(files, path, start, end) == expected


def test_read_faults_unreadable_lines(fault_log):
    files, clock, path = fault_log.files, fault_log.clock, fault_log.path
    append_fault(files, clock, path, tool="ccjin", version="2.3.1", reason="timeout",
                 folder="/w/a", minutes_lost=2.5)
    files.append(path, b'garbage\n{"time":"2025-12-06T05:46:40Z","version":"v","reason":"r","folder":"/a","minutes_lost":1}\n\xff\xfe\n')
    clock.sleep(60)
    append_fault(files, clock, path, tool="ccwuji", version="1.0", reason="error",
                 folder="/w/b", minutes_lost=0.0)
    assert read_faults(files, path, 1764999999, 1765003601) == [
        FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5),
        FaultRecord(1765000060.0, "ccwuji", "1.0", "error", "/w/b", 0.0),
    ]


def test_read_faults_missing_file(fault_log):
    assert read_faults(fault_log.files, fault_log.path, 1765000000, 1765003600) == []


def test_concurrent_append_faults(fault_log):
    fault_log.run_writers(8, 25)
    lines = fault_log.files.read_text(fault_log.path).splitlines()
    assert len(lines) == 200
    assert all(parse_fault_line(line) is not None for line in lines)
    records = read_faults(fault_log.files, fault_log.path, 1765000000, 1765000001)
    expected = Counter({FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout",
                                    "x" * 1491 + f"/writer-{writer}", 2.5): 25
                        for writer in range(8)})
    assert Counter(records) == expected
