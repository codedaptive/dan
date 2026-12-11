"""Index locks in a real ccwuji request folder's git worktree."""
from pathlib import Path
import subprocess
import sys

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("case", ["stale", "held", "outside-gitdir", "non-empty"])
def test_save_paths_with_index_lock(seam_repo, capsys, case):
    repo, git, ccwuji = seam_repo
    request = repo.parent / "request"
    ccwuji(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "test")
    (request / "a/file").write_text("own work\n")
    gitdir = git(request, "git", "rev-parse", "--absolute-git-dir")
    lock = (repo / ".git" if case == "outside-gitdir" else Path(gitdir)) / "index.lock"
    lock.write_bytes(b"x" if case == "non-empty" else b"")
    holder = None
    try:
        if case == "held":
            holder = subprocess.Popen(
                [sys.executable, "-c", "import sys, time; f = open(sys.argv[1]); print('ready', flush=True); time.sleep(300)",
                 str(lock)], stdout=subprocess.PIPE, text=True,
            )
            assert holder.stdout.readline().strip() == "ready"
        if case in ("held", "non-empty"):
            with pytest.raises(layer.JjError, match="index.lock"):
                layer.save_paths(request, ("a/file",), "own work")
            assert lock.exists()
        elif case == "outside-gitdir":
            layer.save_paths(request, ("a/file",), "own work")
            assert lock.exists()
        else:
            try:
                saved = layer.save_paths(request, ("a/file",), "own work")
            except layer.JjError as error:
                pytest.fail(f"save_paths should remove the stale lock: {error}")
            assert len(saved) == 1
            assert saved[0][0] == "a/file"
            assert not lock.exists()
            assert str(lock) in capsys.readouterr().err
    finally:
        if holder is not None:
            holder.terminate()
            holder.wait()
            holder.stdout.close()
