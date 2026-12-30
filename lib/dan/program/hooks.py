"""Compose just the services a hook uses. Most tool calls need neither Git nor a child process."""
import os
import sys
from collections.abc import Callable
from functools import cached_property

from dan.program.local_git import LocalGit


class LocalPorts(LocalGit):
    def __init__(self, env):
        self.env = env

    @cached_property
    def guarded(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env, guarded=True)

    @cached_property
    def generated_crossing(self):
        from dan.paths.walls import generated_crossing
        return generated_crossing

    @cached_property
    def generated_key(self):
        from functools import partial
        from dan.zone.workspace import generated_key
        return partial(generated_key, files=self.files)

    @cached_property
    def is_user(self) -> Callable[[str], bool]:
        from functools import partial
        from dan.team.team import Team
        return partial(Team.is_user, Team)


def lead_dirty_folders(publication_reader: Callable) -> Callable:
    def scan(files, git, records):
        from dan.paths.dirty_folders import dirty_folders

        return dirty_folders(files, git, records,
                             publication=publication_reader(files, records.parent.parent))

    return scan


def session(*, worktree=False):
    from pathlib import Path
    from dan.hooks.session import Session

    root = Path(__file__).resolve().parents[3]
    env = dict(os.environ)
    env.setdefault("HOME", str(Path.home()))
    if worktree:
        env["PATH"] = "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + env.get("PATH", "")
    return Session(LocalPorts(env), env, root=root, cwd=os.getcwd(), python=sys.executable,
                   parent_pid=os.getppid(), stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr)
