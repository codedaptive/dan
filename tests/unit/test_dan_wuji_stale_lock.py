# codechi:test zut
from pathlib import Path

import pytest

from dan.adapters.wuji import Wuji
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.process import Result


@pytest.mark.parametrize(
    "case, duration, expected_exists, expected_stderr",
    [
        ("answered", 0, False, "removed stale {lock}: 0 bytes and no process holds it"),
        ("unanswered", 60, True, "left {lock}: could not check whether a process holds it ("),
    ],
)
def test_command_bounds_stale_lock_check(case, duration, expected_exists, expected_stderr, capsys):
    clock = FakeClock()
    folder = Path("/request")
    gitdir = Path("/gitdir")
    lock = gitdir / "index.lock"
    files = FakeFiles(folder, gitdir, clock=clock)
    files.write_text(folder / ".git", f"gitdir: {gitdir}\n")
    files.write_text(gitdir / "HEAD", "ref: refs/heads/req/a/r1\n")
    files.write_text(lock, "")
    proc = FakeProc(clock)
    proc.programs["/usr/sbin/lsof"] = lambda call: (duration, Result(0, b"p1\ni999\n"))
    proc.programs["/fake/ccwuji"] = lambda call: (0, Result(0, b'{"ok":true}'))
    wuji = Wuji(proc, files, clock, binary="/fake/ccwuji", env={}, history=True)

    assert wuji.command(["status"], folder) == {"ok": True}
    assert files.exists(lock) is expected_exists
    output = capsys.readouterr().err.splitlines()
    assert len(output) == 1
    assert output[0] == expected_stderr.format(lock=lock) if case == "answered" else output[0].startswith(expected_stderr.format(lock=lock))
