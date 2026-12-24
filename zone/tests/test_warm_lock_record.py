# codechi:test zit
"""The warm record and cleanup policy with a private Git namespace and fake process table."""
from dan.paths.env_name import env_name
import json
from pathlib import Path

import pytest

from dan.hooks.session import Session
from dan.hooks.worktree.create import create
from dan.hooks.worktree.remove import remove
from dan.hooks.worktree.warm import warm
from dan.model.process import Result
from dan.testing.hooks import hook_inputs

ROOT = "/home/devlop/team-x/workcrews/A/repo"
DEST = "/home/devlop/team-x/workcrews/A/requests/agent"
LOCK = ROOT + "/.git/worktrees/agent/codeteam-warm.lock"
LOG = str(Path(DEST).with_name("warm-agent.log"))


def lane(**env):
    ctx = Session(**hook_inputs(env, cwd=ROOT))
    ctx.ports.clock.sleep(123)
    ctx.ports.git.init(ROOT)
    ctx.ports.git.commit(ROOT, "base", allow_empty=True)
    ctx.ports.files.ensure_folder(Path(LOCK).parent)
    return ctx


@pytest.mark.parametrize("seat,refuse", [("s1", False), (None, False), ("", False), ("s1", True)])
def test_warm_lock_record(seat, refuse, monkeypatch):
    env = {} if seat is None else {env_name('CODETEAM_SESSION'): seat}
    ctx = lane(**{env_name('CODETEAM_WARM'): "1"}, **env)
    files, proc = ctx.ports.files, ctx.ports.proc
    attempts = []

    def read_only(token, line):
        attempts.append(line)
        raise OSError("write refused")

    if refuse:
        monkeypatch.setattr(files, "write_locked", read_only)

    def child(call):
        assert call.argv == (ctx.python, "/dan/bin/worktree-warm", DEST, LOG)
        assert call.new_session and call.env[env_name('CODETEAM_WARMING')] == "1"
        assert call.pass_fds == (files.info(LOCK).inode,)
        return 10, Result(0)

    proc.programs[ctx.python] = child
    assert str(create(ctx, {"name": "agent"})) == DEST
    assert ctx.stderr.getvalue() == ""
    assert set(ctx.ports.git.repositories) == {ROOT, DEST}
    pid, = proc.processes
    assert proc.pid_alive(pid)
    if refuse:
        assert len(attempts) == 1 and not files.read_bytes(LOCK)
    else:
        row, = files.read_text(LOCK).splitlines()
        assert json.loads(row) == dict(pid=pid, session=seat or None, team="team-x", since=123,
                                       worktree=DEST, tool="warm")
    proc.programs["make"] = lambda call: (0, Result(0))
    files.write(LOG, "stale")
    warm(files, proc, DEST, LOG)
    assert files.read_text(LOG) == "warm ended: 0\n"


@pytest.mark.parametrize("state", ["clean", "dirty", "committed", "unmarked", "agent-tree"])
def test_cold_worktree_cleanup(state):
    ctx = lane(**{env_name('CODETEAM_SESSION'): "s1"})
    files, git = ctx.ports.files, ctx.ports.git
    name = "agent-a1b2c3" if state == "agent-tree" else "agent"
    dest = str(Path(DEST).with_name(name))
    assert str(create(ctx, {"name": name})) == dest
    files.ensure_folder(dest)
    assert not files.exists(str(Path(ROOT) / ".git/worktrees" / name / "codeteam-warm.lock"))
    assert not files.exists(str(Path(dest).with_name(f"warm-{name}.log")))
    assert not ctx.ports.proc.processes
    mark = str(Path(ROOT) / ".git/worktree-hook" / name)
    assert files.read_text(mark) == git.resolve(ROOT) + "\n"
    if state == "dirty":
        git.working(dest).files["new"] = b"x"
    elif state == "committed":
        git.commit(dest, "work", allow_empty=True)
    elif state == "unmarked":
        files.remove(mark)
    remove(ctx, {"worktree_path": dest})
    assert (dest in git.repositories) == (state != "clean")
    assert (f"refs/heads/worktree-{name}" in git.repositories[ROOT].refs) == (state != "clean")
    assert files.exists(mark) == (state in ("dirty", "committed", "agent-tree"))


@pytest.mark.parametrize("env,warmed", [
    ({"CCDAN_WARM": "1"}, False),
    ({"CCDAN_ZONE": "hooks", "MOOT_SWIFT_XCODE": "1"}, False),
    ({"CODETEAM_WARM": "1"}, True),
    ({"CODETEAM_ZONE": "hooks", "MOOT_SWIFT_XCODE": "1"}, True),
])
def test_warm_reads_codeteam_names(env, warmed):
    ctx = lane(**env)
    ctx.ports.proc.programs[ctx.python] = lambda call: (10, Result(0))
    assert str(create(ctx, {"name": "agent"})) == DEST
    assert bool(ctx.ports.proc.processes) == warmed
