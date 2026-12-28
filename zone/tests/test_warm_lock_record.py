# codechi:test zut
"""The warm record and cleanup policy with a private Git namespace and fake process table."""
import json
from pathlib import Path

import pytest

from dan.hooks.session import Session
from dan.hooks.worktree.create import create
from dan.hooks.worktree.remove import remove
from dan.hooks.worktree.warm import warm
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.testing.hooks import hook_inputs

ROOT = "/home/devlop/team-x/workcrews/A/repo"
DEST = "/home/devlop/team-x/workcrews/A/requests/agent"
LOCK = ROOT + "/.git/worktrees/agent/codeteam-warm.lock"
LOG = str(Path(DEST).with_name("warm-agent.log"))


def lane(platform=None, **env):
    inputs = hook_inputs(env, cwd=ROOT, **({"platform": platform} if platform is not None else {}))
    ctx = Session(**inputs)
    ctx.ports.clock.sleep(123)
    ctx.ports.git.init(ROOT)
    ctx.ports.git.commit(ROOT, "base", allow_empty=True)
    ctx.ports.files.ensure_folder(Path(LOCK).parent)
    return ctx


@pytest.mark.parametrize("seat,refuse,platform", [
    ("s1", False, None), (None, False, None), ("", False, None), ("s1", True, None),
    ("s1", False, "win32"), ("s1", False, "linux"),
])
def test_warm_lock_record(seat, refuse, platform, monkeypatch):
    env = {} if seat is None else {"CODETEAM_SESSION": seat}
    ctx = lane(platform=platform, CODETEAM_WARM="1", **env)
    files, proc = ctx.ports.files, ctx.ports.proc
    proc.files = files
    attempts = []
    locks, taken, held = [], [], []
    original_lock, spawn_detached = files.lock, proc.spawn_detached

    def lock(path, **kwargs):
        token = original_lock(path, **kwargs)
        taken.append((path, token))
        return token

    def spawn(argv, **kwargs):
        locks.append(kwargs.get("lock"))
        held.append(original_lock(LOCK, timeout=0))
        if platform is not None and locks[-1] is not None:
            raise ProcessError("lock hand-over refused")
        return spawn_detached(argv, **kwargs)

    monkeypatch.setattr(files, "lock", lock)
    monkeypatch.setattr(proc, "spawn_detached", spawn)

    def read_only(token, line):
        attempts.append(line)
        raise OSError("write refused")

    if refuse:
        monkeypatch.setattr(files, "write_locked", read_only)

    def child(call):
        assert call.argv == (ctx.python, "/dan/bin/worktree-warm", DEST, LOG)
        assert call.new_session and call.env["CODETEAM_WARMING"] == "1"
        assert call.pass_fds == ()
        return 10, Result(0)

    proc.programs[ctx.python] = child
    assert str(create(ctx, {"name": "agent"})) == DEST
    tokens = [token for path, token in taken if Path(path) == Path(LOCK)]
    assert len(tokens) == 1
    if platform == "win32":
        assert locks == [tokens[0], None]
        assert held == [None, None]
    else:
        assert locks == [tokens[0]]
        assert held == [None]
    released = original_lock(LOCK, timeout=0)
    if platform is None:
        assert released is None
    else:
        assert released is not None
        files.unlock(released)
    assert set(ctx.ports.git.repositories) == {ROOT, DEST}
    if platform == "linux":
        assert not proc.processes
        assert "warm not started" in ctx.stderr.getvalue()
        assert not files.read_bytes(LOCK)
    else:
        assert ctx.stderr.getvalue() == ""
        pid, = proc.processes
        assert proc.pid_alive(pid)
        if refuse:
            assert len(attempts) == 1 and not files.read_bytes(LOCK)
        else:
            row, = files.read_text(LOCK).splitlines()
            assert json.loads(row) == dict(pid=pid, session=seat or None, team="team-x", since=123,
                                           worktree=DEST, tool="warm")
    if platform is None:
        ctx.ports.clock.sleep(10)
        released = original_lock(LOCK, timeout=0)
        assert released is not None
        files.unlock(released)
    proc.programs["make"] = lambda call: (0, Result(0))
    files.write(LOG, "stale")
    warm(files, proc, DEST, LOG)
    assert files.read_text(LOG) == "warm ended: 0\n"


@pytest.mark.parametrize("state", ["clean", "dirty", "committed", "unmarked"])
def test_cold_worktree_cleanup(state):
    ctx = lane(CODETEAM_SESSION="s1")
    files, git = ctx.ports.files, ctx.ports.git
    assert str(create(ctx, {"name": "agent"})) == DEST
    files.ensure_folder(DEST)
    assert not files.exists(LOCK) and not files.exists(LOG)
    assert not ctx.ports.proc.processes
    mark = ROOT + "/.git/worktree-hook/agent"
    assert files.read_text(mark) == git.resolve(ROOT) + "\n"
    if state == "dirty":
        git.working(DEST).files["new"] = b"x"
    elif state == "committed":
        git.commit(DEST, "work", allow_empty=True)
    elif state == "unmarked":
        files.remove(mark)
    remove(ctx, {"worktree_path": DEST})
    assert (DEST in git.repositories) == (state != "clean")
    assert ("refs/heads/worktree-agent" in git.repositories[ROOT].refs) == (state != "clean")
    assert files.exists(mark) == (state in ("dirty", "committed"))
