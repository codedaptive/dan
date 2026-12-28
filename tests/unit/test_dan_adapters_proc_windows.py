# codechi:test zut
import os
import signal
import subprocess
from types import SimpleNamespace

import pytest

from dan.adapters.proc_os.kernel32_constants import PROCESS_QUERY_LIMITED_INFORMATION, STILL_ACTIVE
from dan.adapters.proc import ProcAdapter
from dan.fakes.kernel32 import FakeKernel32
from dan.model.errors import ProcessError


@pytest.fixture
def windows():
    system = FakeKernel32({
        10: dict(parent=1, time=133_000_000_001_234_560, command="worker root", cwd="C:\\work"),
        11: dict(parent=10, time=133_000_000_021_234_560, command="worker child", cwd="C:\\work\\child"),
        12: dict(parent=11, time=133_000_000_031_234_560, command="leaf", cwd="C:\\work"),
        13: dict(parent=10, time=133_000_000_001_000_000, command="impostor", cwd="C:\\old"),
        20: dict(parent=1, time=133_000_000_001_234_560, command="worker other", cwd="D:\\other"),
        21: dict(parent=1, time=133_000_000_001_234_560, command="worker hidden", cwd="C:\\hidden", denied=True),
        22: dict(parent=1, time=133_000_000_001_234_560, command="old", cwd="C:\\old", exit=3),
        25: dict(parent=1, time=133_000_000_001_234_560, command="limited live", cwd="C:\\limited",
                 rights=PROCESS_QUERY_LIMITED_INFORMATION),
        26: dict(parent=1, time=133_000_000_001_234_560, command="limited dead", cwd="C:\\limited",
                 exit=3, rights=PROCESS_QUERY_LIMITED_INFORMATION),
    })
    yield system
    assert not system.handles


@pytest.mark.parametrize("pid,started,expected", [
    (99999, None, False), (22, None, False), (10, None, True),
    (10, 1655526399, False), (10, 1655526400, True), (21, None, True),
    (0, None, False), (-1, None, False), ("10", None, False),
    (os.getpid(), None, False), (25, None, True), (26, None, False),
])
def test_pid_alive(windows, pid, started, expected):
    assert ProcAdapter(windows=windows).pid_alive(pid, started=started) is expected


@pytest.mark.parametrize("pid,expected", [
    (10, "1655526400.123456"), (21, None), (99999, None), (22, None), (25, "1655526400.123456"),
])
def test_birth(windows, pid, expected):
    assert ProcAdapter(windows=windows).birth(pid) == expected


@pytest.mark.parametrize("pid,group,fail,expected", [
    (10, False, False, [(10, signal.SIGTERM)]),
    (99999, False, True, []),
    (20, False, True, []),
    (25, False, True, []),
    (10, True, False, [(12, signal.SIGTERM), (11, signal.SIGTERM), (10, signal.SIGTERM)]),
    (0, False, True, []),
])
def test_signal(windows, pid, group, fail, expected):
    if pid == 20:
        windows.table[20]["terminate_fails"] = True
    proc = ProcAdapter(windows=windows)
    if fail:
        with pytest.raises(ProcessError):
            proc.signal(pid, signal.SIGTERM, group=group)
    else:
        proc.signal(pid, signal.SIGTERM, group=group)
    assert windows.terminated == expected
    assert windows.table[20].get("exit", STILL_ACTIVE) == STILL_ACTIVE


@pytest.mark.parametrize("options,sig,group,events,terminated", [
    ({"new_group": True}, "SIGINT", False, [(1, 10)], []),
    ({"new_group": True}, "SIGBREAK", False, [(1, 10)], []),
    ({"new_group": True}, "SIGINT", True, [(1, 10)], []),
    ({"new_group": True}, "SIGTERM", False, [], [(10, 15)]),
    ({}, "SIGINT", False, [], [(10, 2)]),
])
def test_signal_started_group(windows, monkeypatch, options, sig, group, events, terminated):
    monkeypatch.setattr(signal, "SIGBREAK", 21, raising=False)
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: SimpleNamespace(pid=10, stdout=None))
    proc = ProcAdapter(windows=windows)
    assert proc.start_job(["worker"], stream=False, **options) == 10
    proc.signal(10, getattr(signal, sig), group=group)
    assert windows.ctrl_events == events
    assert windows.terminated == terminated


@pytest.mark.parametrize("root,expected,snapshot_fails", [
    (10, {11, 12}, False), (11, {12}, False), (20, set(), False),
    pytest.param(10, set(), True, id="snapshot-fails"),
])
def test_descendants(windows, root, expected, snapshot_fails):
    windows.table[os.getpid()] = dict(parent=10, time=133_000_000_041_234_560, command="caller", cwd="C:\\")
    windows.table[30] = dict(parent=os.getpid(), time=133_000_000_051_234_560, command="caller child", cwd="C:\\")
    windows.snapshot_fails = snapshot_fails
    assert set(ProcAdapter(windows=windows).descendants(root)) == expected


@pytest.mark.parametrize("root,expected", [
    (10, [(12, 15), (11, 15), (10, 15)]),
    (os.getpid(), []),
])
def test_kill_tree(windows, root, expected):
    windows.table[23] = dict(parent=10, time=133_000_000_021_234_560, command="gone", cwd="C:\\", gone=True)
    windows.table[24] = dict(parent=10, time=133_000_000_021_234_560, command="denied", cwd="C:\\", denied=True)
    ProcAdapter(windows=windows).kill_tree(root, signal.SIGTERM)
    assert windows.terminated == expected
    assert windows.table[20].get("exit", STILL_ACTIVE) == STILL_ACTIVE


@pytest.mark.parametrize("pid,expected", [(10, "worker root"), (21, None), (99999, None), (22, None), (25, "limited live")])
def test_command(windows, pid, expected):
    assert ProcAdapter(windows=windows).command(pid) == expected


@pytest.mark.parametrize("pid,expected", [(11, "C:\\work\\child"), (21, None), (99999, None), (22, None), (25, None)])
def test_cwd(windows, pid, expected):
    assert ProcAdapter(windows=windows).cwd(pid) == expected


@pytest.mark.parametrize("pid,expected,snapshot_fails", [
    (10, {11}, False), (11, {12}, False), (20, set(), False),
    pytest.param(10, set(), True, id="snapshot-fails"),
])
def test_children(windows, pid, expected, snapshot_fails):
    windows.snapshot_fails = snapshot_fails
    assert set(ProcAdapter(windows=windows).children(pid)) == expected


@pytest.mark.parametrize("pid", [10, 99999], ids=["live", "gone"])
def test_pgid(windows, pid):
    with pytest.raises(ProcessError):
        ProcAdapter(windows=windows).pgid(pid)


@pytest.mark.parametrize("pid,expected,snapshot_fails", [
    pytest.param(11, 10, False, id="child"),
    pytest.param(12, 11, False, id="grandchild"),
    pytest.param(99999, None, False, id="gone"),
    pytest.param(13, None, False, id="reused-parent"),
    pytest.param(11, None, True, id="snapshot-fails"),
])
def test_parent(windows, pid, expected, snapshot_fails):
    windows.snapshot_fails = snapshot_fails
    proc = ProcAdapter(windows=windows)
    if snapshot_fails:
        with pytest.raises(ProcessError):
            proc.parent(pid)
    else:
        assert proc.parent(pid) == expected


@pytest.mark.parametrize("snapshot_fails", [False, True], ids=["snapshot", "snapshot-fails"])
def test_cwds(windows, snapshot_fails):
    windows.snapshot_fails = snapshot_fails
    proc = ProcAdapter(windows=windows)
    if snapshot_fails:
        with pytest.raises(ProcessError):
            proc.cwds()
    else:
        assert proc.cwds() == {
            10: "C:\\work", 11: "C:\\work\\child", 12: "C:\\work", 13: "C:\\old",
            20: "D:\\other", 21: None, 25: None,
        }


@pytest.mark.parametrize("text,expected", [("worker", {10, 11, 20}), ("impostor", {13}), ("missing", set()),
                                           ("limited", {25})])
def test_find(windows, text, expected):
    windows.table[os.getpid()] = dict(parent=1, time=133_000_000_001_234_560, command="worker caller", cwd="C:\\")
    assert set(ProcAdapter(windows=windows).find(text)) == expected
