"""In-memory worktrees for Git history, prepared copies and queue cleanup."""
from functools import partial
from pathlib import Path

from dan.fakes.git import FakeGit
from dan.fakes.proc import FakeProc
from dan.model.errors import GitError
from dan.model.process import Result


class WorktreeHistory:
    """Exercise land's read-only Git commands against the same in-memory commit graph."""

    def __init__(self, files):
        self.files = files
        self.git = FakeGit(files.clock)
        self.proc = FakeProc(files.clock, files=files)
        self.proc.programs["git"] = self._read

    def commit(self, repo, path, data):
        self.git.working(repo).files[path] = data.encode()
        self.git.stage(repo)
        return self.git.commit(repo, path)

    def _read(self, call):
        try:
            match call.argv:
                case ("git", "-C", repo, "rev-list", "--no-merges", "HEAD", excluded):
                    assert excluded.startswith("^")
                    rows = self.git.log(repo, exclude=(excluded[1:],), merges=False)
                    return 0, Result(0, "".join(row.oid + "\n" for row in rows).encode())
                case ("git", "show", revision):
                    if ":" in revision:
                        path = revision.split(":", 1)[1].encode()
                        if len(path) > 1023 or any(len(part) > 255 for part in path.split(b"/")):
                            return 0, Result(128, stderr=b"path too long")
                    return 0, Result(0, self.git.blob(call.cwd, revision))
                case ("git", "--literal-pathspecs", "ls-tree", "-z", revision, "--", path):
                    entry = self.git.tree(call.cwd, revision, paths=(path,)).get(path)
                    if entry is None or entry.kind != "blob":
                        return 0, Result(0)
                    return 0, Result(0, f"{entry.mode} blob {entry.oid}\t{path}\0".encode())
                case ("git", "cat-file", "blob", oid):
                    return 0, Result(0, self.git.blob(call.cwd, oid))
                case _:
                    raise AssertionError(call.argv)
        except GitError as error:
            return 0, Result(128, stderr=str(error).encode())


class CleanupServices:
    """Run cleanup against the fixture filesystem and inspect detached shell commands."""

    def __init__(self, files):
        self.files = files
        self.clock = files.clock
        self.proc = FakeProc(files.clock, files=files)
        self.proc.programs["sh"] = lambda invocation: (0, Result(0))
        self.emit = partial(print, flush=True)

    def expand(self, value):
        return Path(self.files.expanduser(str(value)))

    def cleanups(self):
        commands = []
        for process in self.proc.processes.values():
            call = process.invocation
            assert call.new_session and not call.stdin and not call.pass_fds
            commands.append(list(call.argv))
        return commands
