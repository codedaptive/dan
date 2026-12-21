# codechi:test zut
from io import StringIO
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.runtime.doors.cmd_install_tool import cmd_install_tool


@pytest.mark.parametrize("final_fails, has_previous, switch_result, omega_present, expected", [
    (False, False, "ok", True, 0),
    (True, False, "ok", True, 1),
    (False, True, "ok", True, 0),
    (False, False, "exit", True, 1),
    (False, False, "timeout", True, 1),
    (False, False, "ok", False, 0),
    (True, False, "ok", False, 1),
], ids=["smoke-passes", "smoke-fails-after-switch-goes-back", "previous-replaced",
        "omega-switch-fails", "omega-switch-times-out", "omega-first-install",
        "omega-first-install-smoke-fails"])
def test_install_tool(final_fails, has_previous, switch_result, omega_present, expected):
    clock = FakeClock()
    home = Path("/home/user")
    build = Path("/build/ccting")
    installed = Path("/home/user/.local/bin/ccting")
    previous = Path("/home/user/.local/bin/ccting.previous")
    staged = Path("/home/user/.local/bin/ccting.staged")
    backup = Path("/home/user/.local/bin/ccting-1.0.0.bak")
    files = FakeFiles(home, clock=clock)
    files.ensure_folder(build.parent)
    files.ensure_folder(installed.parent)
    files.write_text(build, "new")
    files.write_text(installed, "old")
    if has_previous:
        files.write_text(previous, "older")
        files.write_text(backup, "bak")

    proc = FakeProc(clock, files=files)
    for program in ("git", "scp", "ssh", str(staged)):
        proc.programs[program] = lambda invocation: (0, Result(0))
    proc.programs[str(installed)] = lambda invocation: (0, Result(1 if final_fails else 0))
    switch_a = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "claude@omega",
                "mv -f .local/bin/ccting .local/bin/ccting.previous")
    switch_b = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "claude@omega",
                "mv -f .local/bin/ccting.staged .local/bin/ccting")
    rollback = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "claude@omega",
                "mv -f .local/bin/ccting.previous .local/bin/ccting")
    probe = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "claude@omega",
             "test -e .local/bin/ccting")
    remove = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "claude@omega",
              "rm -f .local/bin/ccting")
    proc.programs["ssh"] = lambda invocation: (
        31 if invocation.argv == switch_a and switch_result == "timeout" else 0,
        Result(1 if (invocation.argv == probe and not omega_present) or
               (invocation.argv == switch_a and (switch_result == "exit" or not omega_present)) else 0),
    )
    out = StringIO()

    result = cmd_install_tool(files, proc, home, "ccting", build, out)
    calls = [process.invocation.argv for process in proc.processes.values()]
    assert ("scp", "-p", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "/build/ccting",
            "claude@omega:.local/bin/ccting.staged") in calls
    ssh = [call for call in calls if call[0] == "ssh"]
    if omega_present:
        assert switch_a in ssh
    else:
        assert probe in ssh
        assert switch_a not in ssh
        assert switch_b in ssh and ssh.index(probe) < ssh.index(switch_b)
    assert result == expected
    if switch_result != "ok":
        assert files.read_bytes(installed) == b"old"
        assert switch_b not in ssh and rollback not in ssh
        if switch_result == "timeout":
            assert "mismatched" in out.getvalue()
        return
    assert switch_b in ssh
    if omega_present:
        assert ssh.index(switch_a) < ssh.index(switch_b)
    assert ("/home/user/.local/bin/ccting.staged", "--version") in calls
    staged_status = [call for call in calls if call[:2] == (str(staged), "status")]
    assert len(staged_status) == 1 and len(staged_status[0]) == 3
    assert ("/home/user/.local/bin/ccting", "--version") in calls
    assert any(call[0] == "git" for call in calls)

    if final_fails:
        assert files.read_bytes(installed) == b"old"
        if omega_present:
            assert rollback in ssh and ssh.index(switch_b) < ssh.index(rollback)
        else:
            assert rollback not in ssh
            assert remove in ssh and ssh.index(switch_b) < ssh.index(remove)
    else:
        assert files.read_bytes(installed) == b"new"
        assert files.read_bytes(previous) == b"old"
        assert not files.exists(staged)
        assert rollback not in ssh
        assert ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "claude@omega",
                ".local/bin/ccting --version") in ssh
        final_status = [call for call in calls if call[:2] == (str(installed), "status")]
        assert len(final_status) == 1 and len(final_status[0]) == 3
        assert staged_status[0][2] != final_status[0][2]
    if has_previous:
        assert files.read_bytes(backup) == b"bak"
        assert set(files.list_folder(Path("/home/user/.local/bin"))) == {
            "ccting", "ccting.previous", "ccting-1.0.0.bak"}
