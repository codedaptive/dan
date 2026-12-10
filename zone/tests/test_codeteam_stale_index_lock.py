"""Decide whether a request worktree's index lock can be removed."""
from types import SimpleNamespace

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
def test_remove_stale_index_lock(load_share, tmp_path, capsys, head, code, stderr, removed, called, reported):
    remove = load_share("codeteam_stale_index_lock.py").remove_stale_index_lock
    folder = tmp_path / "request"
    folder.mkdir()
    gitdir = tmp_path / "gitdir"
    gitdir.mkdir()
    (folder / ".git").write_text(f"gitdir: {gitdir}\n")
    (gitdir / "HEAD").write_text(f"ref: {head}\n")
    lock = gitdir / "index.lock"
    lock.write_bytes(b"")
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=code, stdout="", stderr=stderr)

    assert remove(folder, run) is None
    assert lock.exists() is not removed
    assert calls == ([(["/usr/sbin/lsof", str(lock)], {"capture_output": True, "text": True})] if called else [])
    output = capsys.readouterr().err
    if reported:
        assert str(lock) in output
        assert len(output.splitlines()) == 1
        if stderr:
            assert "could not check" in output
    else:
        assert output == ""
