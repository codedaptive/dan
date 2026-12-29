from io import StringIO
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.hook_team import FakeHookTeam
from dan.fakes.proc import FakeProc
from dan.fakes.team_memory import FakeTeamMemory
from dan.model.team import Session


def hook_inputs(env=None, raw="", *, cwd="/", root="/dan", files=None, memory_grants=(), seats=(),
                platform="linux", read_codex_turn=lambda files, path: None):
    def memory_check(scope: str, kind: str, action: str, *, target: str | None = None,
                     agent: str | None = None) -> str | None:
        key = f"{scope} {kind} {action}"
        refusal = f"no {action} for {kind} in {scope}"
        if target is not None:
            key += f" target={target}"
            refusal += f" for {target}"
        if agent is not None:
            key += f" agent={agent}"
            refusal += f" as {agent}"
        return None if key in memory_grants else refusal

    clock = files.clock if files else FakeClock()
    files = files or FakeFiles(clock=clock)
    git = FakeGit(clock)
    env = {"HOME": "/home", **(env or {})}
    team = FakeHookTeam(
        Session(seat["key"], seat["display"], "lane", "", Path(root),
                home=Path(seat["home"]) if seat["home"] is not None else None)
        for seat in seats
    )
    ports = SimpleNamespace(clock=clock, files=files, proc=FakeProc(clock, cwd=cwd, env=env, files=files), git=git,
                            guarded=git, team_memory=FakeTeamMemory(), team=team, memory_check=memory_check)
    return dict(ports=ports, env=env, cwd=cwd, root=Path(root), python="python3", parent_pid=123,
                stdin=StringIO(raw), stdout=StringIO(), stderr=StringIO(), platform=platform,
                read_codex_turn=read_codex_turn)
