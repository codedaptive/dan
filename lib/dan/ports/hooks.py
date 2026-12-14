"""The capabilities shared by the per-event guards."""
from collections.abc import Callable
from typing import Protocol

from dan.ports.ccjin import ReceiptJin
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
    git: HookGit
    guarded: HookGit
    jin: ReceiptJin | None
    generated_key: Callable
    generated_crossing: Callable
    record_review: Callable
