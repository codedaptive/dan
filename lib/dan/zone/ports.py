"""Zone dependencies supplied once per invocation."""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

from dan.paths.env_name import env_name
from dan.paths.queue import queue_path
from dan.ports.ccjin import Jin
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.git import GitHistory, GitIndex, GitRefs, GitWorktrees
from dan.ports.launchd import Launchd
from dan.ports.proc import Proc
from dan.ports.wuji import Wuji
from dan.ports.zone import ZoneRules


_TEAM_PATHS = (
    env_name("CODETEAM_MANIFEST"),
    env_name("CODETEAM_QUEUE_DIR"),
    env_name("CODETEAM_EXCHANGE"),
)


class Git(GitRefs, GitHistory, GitIndex, GitWorktrees, Protocol):
    """The portion of Git a zone needs."""


@dataclass
class ZoneContext:
    files: Files
    clock: Clock
    rules: ZoneRules
    env: dict[str, str]
    cwd: Path
    root: Path
    home: Path
    uid: int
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
    host: str
    fallback_ticket: str | None = field(default=None, kw_only=True)

    @property
    def queue(self) -> Path:
        return queue_path(self.env, self.expand, lambda: self.root)


@dataclass
class Ports(ZoneContext):
    proc: Proc
    git: Git
    wuji_git: Git
    guarded_git: Git
    jin: Jin
    wuji: Wuji
    launchd: Launchd
    tree_cpu: Callable[[int], dict[int, float] | None]
    build_jobs: Callable[[dict | None], int]
    request_changes: Callable[[Path], list[str] | None] | None = None
    request_base: Callable[[Path], str | None] | None = None
    job_pid_alive: Callable[[dict], bool] | None = None
    held_ticket: Callable[[dict[str, str]], bool] | None = None
    zit_lock: Callable[[Path], tuple[str, Path] | None] | None = None


def local_time(clock: Clock) -> datetime:
    return datetime.fromtimestamp(clock.now()).astimezone()


def zone_environment(environ, expand):
    """Resolve team paths once so a queued child gets the same absolute paths as its caller."""
    env = dict(environ)
    for name in _TEAM_PATHS:
        if env.get(name):
            env[name] = expand(env[name])
    return env
