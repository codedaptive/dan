"""Zone dependencies supplied once per invocation."""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

from dan.paths.queue import queue_path
from dan.ports.ccjin import Jin
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.git import GitHistory, GitIndex, GitRefs, GitWorktrees, Paths
from dan.ports.launchd import Launchd
from dan.ports.proc import Proc
from dan.ports.zone import ZoneRules


class TrackedFiles(Protocol):
    """The tracked files of a repository."""

    def files(self, repo: str, *, paths: Paths = ()) -> list[str]: ...


class Git(GitRefs, GitHistory, GitIndex, GitWorktrees, Protocol):
    """The portion of Git a zone needs."""


@dataclass
class ZoneContext:
    files: Files
    clock: Clock
    rules: ZoneRules
    env: dict[str, str] = field(repr=False)
    cwd: Path
    root: Path
    home: Path
    uid: int | None
    pid: int
    cpu_count: int | None
    system: str
    load: Callable
    usage: Callable
    expand: Callable
    which: Callable
    matches: Callable
    nonce: Callable
    fallback: str

    @property
    def queue(self) -> Path:
        return queue_path(self.env, self.expand, lambda: self.root)


@dataclass
class Ports(ZoneContext):
    proc: Proc
    git: Git
    wuji_git: Git
    jin: Jin
    launchd: Launchd
    tree_cpu: Callable[[int], dict[int, float] | None]
    read_table: Callable[[], dict[int, tuple[int, float]]]


def local_time(clock: Clock) -> datetime:
    return datetime.fromtimestamp(clock.now()).astimezone()


def zone_environment(environ, expand):
    """Resolve team paths once so a queued child gets the same absolute paths as its caller."""
    env = dict(environ)
    for name in ("CODETEAM_MANIFEST", "CODETEAM_QUEUE_DIR", "CODETEAM_EXCHANGE"):
        if env.get(name):
            env[name] = expand(env[name])
    return env
