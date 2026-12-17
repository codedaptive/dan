# codechi:test zit
"""Decide whether a request worktree's index lock can be removed."""
from dan.model.process import Result

import pytest


@pytest.mark.parametrize(
    "head,code,stderr,removed,called,reported",
    [
        pytest.param("refs/heads/req/a/r1", 1, "", True, True, True, id="stale"),
        pytest.param("refs/heads/req/a/r1", 0, "", False, True, False, id="held"),
        pytest.param("refs/heads/req/a/r1", 1, "cannot inspect", False, True, True, id="check-error"),
        pytest.param("refs/heads/zone/a", 1, "", False, False, False, id="other-branch"),
    ],
)
def test_remove_stale_index_lock(wire, tmp_path, capsys, head, code, stderr, removed, called, reported):
    folder = tmp_path / "request"
    gitdir = tmp_path / "gitdir"
    files = wire.files
    files.ensure_folder(folder)
    files.ensure_folder(gitdir)
    files.write_text(folder / ".git", f"gitdir: {gitdir}\n")
    files.write_text(gitdir / "HEAD", f"ref: {head}\n")
    lock = gitdir / "index.lock"
    files.write_text(lock, "")
    calls = []

    def inspect(call):
        calls.append(call.argv)
        return 0, Result(code, b"", stderr.encode())

    wire.proc.programs["/usr/sbin/lsof"] = inspect
    wire.proc.programs[wire.binary] = lambda call: (0, Result(0, b'{"ok":true}'))
    assert wire.flow.wuji.command(["status"], folder) == {"ok": True}
    assert files.exists(lock) is not removed
    assert calls == ([("/usr/sbin/lsof", str(lock))] if called else [])
    output = capsys.readouterr().err
    if reported:
        assert str(lock) in output
        assert len(output.splitlines()) == 1
        if stderr:
            assert output == f"left {lock}: could not check whether a process holds it (lsof exited {code}: {stderr})\n"
        else:
            assert output == f"removed stale {lock}: 0 bytes and no process holds it\n"
    else:
        assert output == ""
