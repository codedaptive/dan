# codechi:test zut
import plistlib
from pathlib import Path

from dan.adapters.panes import TerminalPanes
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.launchd import FakeLaunchctl
from dan.fakes.proc import FakeProc
from dan.model.process import Result


def test_ensure_server_writes_launchd_plist():
    clock = FakeClock()
    directory = Path("/state/launchd")
    files = FakeFiles(directory, clock=clock)
    jobs = FakeLaunchctl(clock)
    jobs.files = files
    proc = FakeProc(clock)
    label = "com.codeteam.codeteam2.herdr.team"
    proc.programs["/opt/bin/herdr"] = lambda _: (
        0, Result(0, b"status: running" if label in jobs.running else b"status: stopped")
    )
    panes = TerminalPanes(
        proc, files, clock, "team", launchd=jobs, directory=directory,
        herdr="/opt/bin/herdr", tmux="tmux", socket="private", use_terminal=False,
        env={"HOME": "/Users/u", "PATH": "/usr/local/bin:/usr/bin", "EXTRA": "value",
             "HERDR_SOCKET_PATH": "/old/socket"},
    )

    assert panes.ensure_server("/logs/herdr.log")
    assert files.read_bytes(directory / f"{label}.plist") == plistlib.dumps({
        "Label": "com.codeteam.codeteam2.herdr.team",
        "ProgramArguments": ["/opt/bin/herdr", "server", "--session", "team"],
        "EnvironmentVariables": {
            "HOME": "/Users/u", "PATH": "/opt/homebrew/bin:/Users/u/.local/bin:/usr/local/bin:/usr/bin",
            "EXTRA": "value", "HERDR_SESSION": "team",
        },
        "StandardInPath": "/dev/null",
        "StandardOutPath": "/logs/herdr.log",
        "StandardErrorPath": "/logs/herdr.log",
        "WorkingDirectory": "/Users/u",
        "RunAtLoad": True,
        "ProcessType": "Interactive",
    })
