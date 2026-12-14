"""Git answers are values. A missing required object or a refused write is a GitError."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Commit:
    oid: str
    tree: str
    parents: tuple[str, ...]
    timestamp: int
    author: str
    message: str
    email: str
    trailers: tuple[str, ...]


@dataclass(frozen=True)
class Entry:
    mode: str
    kind: str
    oid: str


@dataclass(frozen=True)
class Change:
    path: str
    status: str
    old: Entry | None
    new: Entry | None
    source: str | None = None


@dataclass(frozen=True)
class Worktree:
    path: str
    head: str
    branch: str | None
    locked: bool = False
    prunable: bool = False
