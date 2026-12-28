# codechi:test zit
import os
import time

import pytest

from dan.adapters.proc_os.kernel32_constants import (
    CREATE_NEW_PROCESS_GROUP,
    CTRL_BREAK_EVENT,
    PROCESS_QUERY_INFORMATION,
    PROCESS_QUERY_LIMITED_INFORMATION,
    PROCESS_VM_READ,
)


@pytest.mark.parametrize("live", [False, True])
def test_open_process(seam, live):
    kernel, pid, _, _, _ = seam
    handle = kernel.open_process(pid if live else 0, PROCESS_QUERY_LIMITED_INFORMATION)
    if live:
        assert handle is not None
        kernel.close(handle)
    else:
        assert handle is None


def test_last_error(seam):
    kernel = seam[0]
    assert kernel.open_process(0, PROCESS_QUERY_LIMITED_INFORMATION) is None
    assert kernel.last_error() == 87


def test_exit_code(seam, opened):
    assert seam[0].exit_code(opened) == 259


def test_creation_time(seam, opened):
    created = seam[0].creation_time(opened)
    assert created is not None
    assert 132_223_104_000_000_000 < created <= time.time_ns() // 100 + 116_444_736_000_000_000 + 10_000_000


def test_command_line(seam, opened):
    command = seam[0].command_line(opened)
    assert command is not None
    assert seam[2] in command


def test_current_directory(seam):
    kernel, pid, _, folder, _ = seam
    handle = kernel.open_process(pid, PROCESS_QUERY_INFORMATION | PROCESS_VM_READ)
    assert handle is not None
    try:
        cwd = kernel.current_directory(handle)
        assert cwd is not None
        assert os.path.normcase(os.path.realpath(cwd)) == os.path.normcase(os.path.realpath(folder))
    finally:
        kernel.close(handle)


def test_snapshot(seam):
    kernel, pid, _, _, _ = seam
    assert (pid, os.getpid()) in kernel.snapshot()


@pytest.mark.parametrize("snapshot_fails", [False, True], ids=["snapshot", "snapshot-fails"])
def test_strict_snapshot(seam, snapshot_fails):
    kernel, pid, _, _, child = seam
    if snapshot_fails:
        if child is not None:
            pytest.skip("snapshot failure is fake-only")
        kernel.snapshot_fails = True
        assert kernel.strict_snapshot() is None
        assert kernel.snapshot() == []
    else:
        assert (pid, os.getpid()) in kernel.strict_snapshot()


def test_terminate(seam, opened):
    kernel, _, _, _, child = seam
    assert kernel.terminate(opened, 7) is True
    if child is not None:
        child.wait(timeout=10)
    assert kernel.exit_code(opened) == 7


def test_generate_console_ctrl_event(console_group):
    kernel, pid, child = console_group
    assert (CTRL_BREAK_EVENT, CREATE_NEW_PROCESS_GROUP) == (1, 0x200)
    assert kernel.generate_console_ctrl_event(1, pid) is True
    if child is None:
        assert kernel.ctrl_events == [(1, pid)]
    else:
        assert child.wait(timeout=10) == 3


def test_close(seam):
    kernel, pid, _, _, _ = seam
    handle = kernel.open_process(pid, PROCESS_QUERY_LIMITED_INFORMATION)
    assert handle is not None
    assert kernel.close(handle) is None
    assert kernel.exit_code(handle) is None
