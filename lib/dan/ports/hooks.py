"""The capabilities shared by the per-event guards."""
from collections.abc import Callable
from typing import Protocol

from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.git import GitHistory, GitIndex, GitRefs, GitRemotes, GitWorktrees
from dan.ports.hook_team import HookTeam
from dan.ports.proc import Proc
from dan.ports.team_memory import TeamMemory


class HookGit(GitRefs, GitHistory, GitIndex, GitWorktrees, GitRemotes, Protocol):
    """The guard uses both the session and the pinned view of Git."""


class HookPorts(Protocol):
    files: Files
    clock: Clock
    proc: Proc
    git: HookGit
    guarded: HookGit
    generated_key: Callable
    generated_crossing: Callable
    team_memory: TeamMemory
    team: HookTeam
    memory_check: Callable[..., str | None]
