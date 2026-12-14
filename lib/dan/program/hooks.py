"""Compose just the services a hook uses. Most tool calls need neither Git nor a child process."""
import os
import sys
from functools import cached_property


class LocalPorts:
    def __init__(self, env):
        self.env = env

    @cached_property
    def files(self):
        from dan.adapters.files import LocalFiles
        return LocalFiles()

    @cached_property
    def clock(self):
        from dan.adapters.clock import SystemClock
        return SystemClock()

    @cached_property
    def proc(self):
        from dan.adapters.proc import ProcAdapter
        return ProcAdapter()

    @cached_property
    def git(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env)

    @cached_property
    def guarded(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env, guarded=True)

    @cached_property
    def generated_crossing(self):
        from codeteam_generated_crossing import generated_crossing
        return generated_crossing

    @cached_property
    def generated_key(self):
        from codeteam_generated_key import generated_key
        return generated_key

    @cached_property
    def record_review(self):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "zone"))
        from zone_tool.record_review import record_review
        return record_review

    @cached_property
    def jin(self):
        from codeteam_find_tool import find_tool
        from dan.adapters.ccjin import Ccjin
        binary, _ = find_tool("ccjin")
        return Ccjin(self.proc, binary) if binary else None


def session(*, worktree=False):
    from pathlib import Path
    from dan.hooks.session import Session

    root = Path(__file__).resolve().parents[3]
    env = dict(os.environ)
    env.setdefault("HOME", str(Path.home()))
    if worktree:
        env["PATH"] = "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + env.get("PATH", "")
    sys.path.append(str(root / "share"))
    return Session(LocalPorts(env), env, root=root, cwd=os.getcwd(), python=sys.executable,
                   parent_pid=os.getppid(), stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr)
