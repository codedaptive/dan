from io import StringIO
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.hook_team import FakeHookTeam
from dan.fakes.proc import FakeProc
from dan.fakes.team_memory import FakeTeamMemory


def hook_inputs(env=None, raw="", *, cwd="/", root="/dan", files=None):
    clock = files.clock if files else FakeClock()
    files = files or FakeFiles(clock=clock)
    git = FakeGit(clock)
    env = {"HOME": "/home", **(env or {})}
    ports = SimpleNamespace(clock=clock, files=files, proc=FakeProc(clock, cwd=cwd, env=env), git=git, guarded=git,
                            team_memory=FakeTeamMemory(), team=FakeHookTeam())
    return dict(ports=ports, env=env, cwd=cwd, root=Path(root), python="python3", parent_pid=123,
                stdin=StringIO(raw), stdout=StringIO(), stderr=StringIO())
