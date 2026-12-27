"""The capabilities shared by the per-event guards."""
from collections.abc import Callable, Mapping
from typing import Protocol

from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.git import GitHistory, GitIndex, GitRefs, GitRemotes, GitWorktrees
from dan.ports.proc import Proc


class HookGit(GitRefs, GitHistory, GitIndex, GitWorktrees, GitRemotes, Protocol):
    """The guard uses both the session and the pinned view of Git."""


class HookPorts(Protocol):
    files: Files
    clock: Clock
    proc: Proc
    env: Mapping[str, str]
    git: HookGit
    guarded: HookGit
    generated_key: Callable
    generated_crossing: Callable
    is_user: Callable[[str], bool]
