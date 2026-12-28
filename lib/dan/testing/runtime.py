"""Session dependencies shared by runtime tests and adapter contracts."""
import sys
from pathlib import Path
from types import SimpleNamespace


def runtime_ports(shared_files):
    from dan.fakes.git import FakeGit
    from dan.fakes.launchd import FakeLaunchctl
    from dan.fakes.proc import FakeProc
    from dan.fakes.session import CommandFailed, FakeCommand, FakeOwnedSpawn
    from dan.ports.session import SweepState

    proc = FakeProc(shared_files.clock, files=shared_files)
    ports = SimpleNamespace(
        files=shared_files, clock=shared_files.clock, proc=proc, run=FakeCommand(proc),
        env={}, checkout=Path("/tools"), agents=Path("/agents"), home=Path("/home/user"),
        launchd=FakeLaunchctl(shared_files.clock), state=SweepState(),
        git=FakeGit(shared_files.clock),
        plugin_writer=None, open_team=None, open_panes=None, stdout=lambda: sys.stdout, stderr=lambda: sys.stderr,
        published_file=lambda: "v55-published.jsonl", command_error=CommandFailed,
        python="/python", platform="darwin", system="Darwin",
    )
    ports.spawn_owned = FakeOwnedSpawn(proc, ports.stderr)
    return ports
