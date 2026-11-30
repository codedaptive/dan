import shlex

import pytest


@pytest.mark.parametrize(
    "function,git_output,expected",
    [
        ("build_worktree", "worktree", "worktree"),
        ("warm_lock", "gitdir", "gitdir/codeteam-warm.lock"),
    ],
)
def test_slot_slow_git(slot, tmp_path, monkeypatch, function, git_output, expected):
    (tmp_path / "gitdir").mkdir()
    (tmp_path / "gitdir" / "codeteam-warm.lock").touch()
    git = tmp_path / "git"
    git.write_text(f"#!/bin/sh\nsleep 3\nprintf '%s\\n' {shlex.quote(str(tmp_path / git_output))}\n")
    git.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.delenv("CODETEAM_WARMING", raising=False)

    assert getattr(slot, function)() == str(tmp_path / expected)
