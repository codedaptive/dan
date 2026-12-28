# codechi:test zit
import json
import os
from collections import Counter
from io import StringIO
from pathlib import Path

import pytest

from dan.failures.append_fault import append_fault
from dan.failures.append_unless_logged import append_unless_logged
from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.failures.read_faults import read_faults
from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.model.fault_record import FaultRecord


@pytest.mark.parametrize("seed,tool,version,reason,folder,delay,expected,records", [
    (None, "ccjin", "2.3.1", "timeout", "/w/a", 60,
     FaultRecord(1765000060.0, "ccjin", "2.3.1", "timeout", "/w/a", 7.0),
     [FaultRecord(1765000060.0, "ccjin", "2.3.1", "timeout", "/w/a", 7.0)]),
    (0, "ccjin", "2.3.1", "timeout", "/w/a", 60, None,
     [FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5)]),
    (120, "ccjin", "2.3.1", "timeout", "/w/a", 0,
     FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 7.0),
     [FaultRecord(1765000120.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5),
      FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 7.0)]),
    (0, "ccjin", "2.3.1", "timeout", "/w/a", 61,
     FaultRecord(1765000061.0, "ccjin", "2.3.1", "timeout", "/w/a", 7.0),
     [FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5),
      FaultRecord(1765000061.0, "ccjin", "2.3.1", "timeout", "/w/a", 7.0)]),
    (0, "ccwuji", "2.3.1", "timeout", "/w/a", 60,
     FaultRecord(1765000060.0, "ccwuji", "2.3.1", "timeout", "/w/a", 7.0),
     [FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5),
      FaultRecord(1765000060.0, "ccwuji", "2.3.1", "timeout", "/w/a", 7.0)]),
    (0, "ccjin", "2.4", "timeout", "/w/a", 60,
     FaultRecord(1765000060.0, "ccjin", "2.4", "timeout", "/w/a", 7.0),
     [FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5),
      FaultRecord(1765000060.0, "ccjin", "2.4", "timeout", "/w/a", 7.0)]),
    (0, "ccjin", "2.3.1", "error", "/w/a", 60,
     FaultRecord(1765000060.0, "ccjin", "2.3.1", "error", "/w/a", 7.0),
     [FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5),
      FaultRecord(1765000060.0, "ccjin", "2.3.1", "error", "/w/a", 7.0)]),
    (0, "ccjin", "2.3.1", "timeout", "/w/b", 60,
     FaultRecord(1765000060.0, "ccjin", "2.3.1", "timeout", "/w/b", 7.0),
     [FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5),
      FaultRecord(1765000060.0, "ccjin", "2.3.1", "timeout", "/w/b", 7.0)]),
], ids=["empty", "same-key", "same-key-ahead", "same-key-past-window", "tool", "version", "reason", "folder"])
def test_append_unless_logged(fault_log, seed, tool, version, reason, folder, delay, expected, records):
    files, clock, path = fault_log.files, fault_log.clock, fault_log.path
    if seed is not None:
        files.ensure_folder(Path(path).parent)
        files.append(path, format_fault_line(FaultRecord(1765000000.0 + seed, "ccjin", "2.3.1",
                                                        "timeout", "/w/a", 2.5)), mode=0o600, locked=True)
    before = files.read_text(path) if seed is not None else None
    clock.sleep(delay)
    result = append_unless_logged(files, clock, path, tool=tool, version=version, reason=reason,
                                  folder=folder, minutes_lost=7.0)
    assert result == expected
    assert read_faults(files, path, 1764999999, 1765003601) == records
    if expected is None:
        assert files.read_text(path) == before


@pytest.mark.parametrize("case", [
    "written", "duplicate", "repeat", "runtime-error", "os-error",
])
def test_append_unless_logged_then(fault_log, case):
    files, clock, path = fault_log.files, fault_log.clock, fault_log.path
    received, notices, notice_counts = [], [], []
    error = OSError("callback failed") if case == "os-error" else RuntimeError("callback failed")

    def then(record):
        token = files.lock(f"{path}.lock", timeout=0)
        if token is not None:
            files.unlock(token)
        assert token is None
        received.append(record)
        if case == "repeat":
            raise_repeated_fault(files, clock, path, record.reason, "orc",
                                 lambda to, message: notices.append((to, message)), tool=record.tool, team=None)
            notice_counts.append(len(notices))
        if case in ("runtime-error", "os-error"):
            raise error

    def write(folder, callback):
        return append_unless_logged(files, clock, path, tool="ccjin", version="2.3.1", reason="timeout",
                                    folder=folder, minutes_lost=2.5, **callback)

    if case == "duplicate":
        write("/w/a", {})
    if case in ("runtime-error", "os-error"):
        with pytest.raises(type(error)) as raised:
            write("/w/a", {"then": then})
        assert raised.value is error
        token = files.lock(f"{path}.lock", timeout=0)
        assert token is not None
        files.unlock(token)
        assert received == [FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5)]
        return

    first = write("/w/a", {"then": then})
    if case == "duplicate":
        assert first is None
        assert received == []
    else:
        assert first == FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5)
        assert received == [first]
    if case == "repeat":
        second = write("/w/b", {"then": then})
        assert second == FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/b", 2.5)
        assert received == [first, second]
        assert notice_counts == [0, 1]
        assert len(notices) == 1
        assert notices[0][0] == "orc"


@pytest.mark.parametrize("sink", [
    pytest.param(False, id="default-stderr"),
    pytest.param(True, id="supplied-stderr"),
])
@pytest.mark.parametrize("lock_exists", [
    pytest.param(False, id="lock-create-refused"),
    pytest.param(True, id="locked-path"),
])
def test_append_unless_logged_unwritable(fault_log, request, capsys, lock_exists, sink):
    files, clock, path = fault_log.files, fault_log.clock, fault_log.path
    folder = Path(path).parent
    files.ensure_folder(folder)
    if lock_exists:
        files.append(f"{path}.lock", b"")
    disk = request.node.callspec.params["fault_log"] == "disk"
    if disk:
        os.chmod(folder, 0o500)
    else:
        files.read_only.add(folder)
    try:
        writer = StringIO()
        options = {"stderr": writer} if sink else {}
        result = append_unless_logged(files, clock, path, tool="ccjin", version="1.0", reason="timeout",
                                      folder="/w/a", minutes_lost=2.5, **options)
        err = capsys.readouterr().err
        assert result is None
        if sink:
            assert err == ""
            err = writer.getvalue()
        assert err.count("\n") == 1 and len(err.splitlines()) == 1 and err.endswith("\n")
        assert err.startswith("Could not write the fault log ")
        assert not files.exists(path)
    finally:
        if disk:
            os.chmod(folder, 0o700)


@pytest.mark.parametrize("seeded", [
    pytest.param(False, id="past-deadline-own-reason"),
    pytest.param(True, id="past-deadline-already-logged"),
])
def test_append_unless_logged_held(request, files, lock_clock, record_folder, wait_clock, seeded):
    if request.node.callspec.params["files"] != "memory":
        pytest.skip("default bound uses the fake clock")
    path = record_folder / "faults.log"
    if seeded:
        files.append(path, format_fault_line(FaultRecord(lock_clock.now(), "ccjin", "1.0", "unreadable-record", "/w/a", 2.5)))
    holder = files.lock(f"{path}.lock")
    assert holder is not None
    released = []
    wait_clock[1](1801, lambda: (released.append(True), files.unlock(holder)))
    result = append_unless_logged(files, lock_clock, path, tool="ccjin", version="1.0", reason="unreadable-record",
                                  folder="/w/a", minutes_lost=2.5, window=3600, match_version=True)
    lines = [json.loads(line) for line in files.read_text(path).splitlines()]
    assert released == []
    assert len(lines) == 2
    stall = [line for line in lines if line["reason"] == "lock-wait"]
    caller = [line for line in lines if line["reason"] == "unreadable-record"]
    assert len(stall) == len(caller) == 1
    assert stall[0]["folder"] == f"{path}.lock"
    if seeded:
        assert result is None
        assert all("detail" not in line for line in lines)
    else:
        assert result == FaultRecord(1800.0, "ccjin", "1.0", "unreadable-record", "/w/a", 2.5)
        assert caller[0]["detail"] == "unlocked"


@pytest.mark.parametrize("bound", [
    pytest.param(None, id="default-bound"),
    pytest.param(0.05, id="explicit-bound"),
])
def test_append_fault_held(request, files, lock_clock, record_folder, wait_clock, bound):
    if bound is None and request.node.callspec.params["files"] != "memory":
        pytest.skip("default bound uses the fake clock")
    path = record_folder / "faults.log"
    holder = files.lock(path)
    assert holder is not None
    released = []
    wait_clock[1](1801 if bound is None else 2, lambda: (released.append(True), files.unlock(holder)))
    options = {} if bound is None else {"lock_bound": bound}
    result = append_fault(files, lock_clock, path, tool="ccjin", version="1.0", reason="timeout",
                          folder="/w/a", minutes_lost=2.5, **options)
    lines = files.read_text(path).splitlines()
    assert released == []
    assert len(lines) == 1
    assert result == parse_fault_line(lines[0])
    assert result.reason == "timeout"
    assert json.loads(lines[0])["reason"] == "timeout"
    assert json.loads(lines[0])["detail"] == "unlocked"
    assert isinstance(result.id, str) and result.id and result.id == json.loads(lines[0])["id"]


def test_append_fault_round_trip(fault_log):
    files, clock, path = fault_log.files, fault_log.clock, fault_log.path
    clock.sleep(0.75)
    first = append_fault(files, clock, path, tool="ccjin", version="2.3.1", reason="timeout",
                         folder="/w/a", minutes_lost=2.5)
    twin = append_fault(files, clock, path, tool="ccjin", version="2.3.1", reason="timeout",
                        folder="/w/a", minutes_lost=2.5)
    clock.sleep(60)
    second = append_fault(files, clock, path, tool="ccwuji", version="1.0", reason="error",
                          folder="/w/b", minutes_lost=0.0)
    long = append_fault(files, clock, path, tool="h" + "x" * 500 + "T", version="2.3.1", reason="timeout",
                        folder="f" * 3000 + "/end", minutes_lost=1.0)
    assert first == twin == FaultRecord(1765000000.0, "ccjin", "2.3.1", "timeout", "/w/a", 2.5)
    assert second == FaultRecord(1765000060.0, "ccwuji", "1.0", "error", "/w/b", 0.0)
    assert long.folder.endswith("/end") and len(long.folder) < 2048
    lines = files.read_text(path).splitlines()
    for record, line in zip((first, twin, second, long), lines):
        assert isinstance(record.id, str) and record.id and record.id == json.loads(line)["id"]
    assert first.id != twin.id
    assert read_faults(files, path, 1764999999, 1765003601) == [first, twin, second, long]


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
