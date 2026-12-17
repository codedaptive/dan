# codechi:test zit
"""The prepared mark follows a warm clone under one nonblocking lock."""
from functools import partial
from unittest.mock import Mock

import pytest

from dan.integration.warm_itest import warm_itest


@pytest.fixture
def warm(shared_files, tmp_path, worktree_history):
    root, dest = tmp_path / "team", tmp_path / "dest"
    for repo in (root / "land" / "itest", dest):
        shared_files.ensure_folder(repo / ".git")
        worktree_history.git.init(str(repo))
    return partial(warm_itest, root, dest, files=shared_files, git_dir=worktree_history.git.git_dir,
                   copy=shared_files.copy_metadata_and_bytes)


def test_free_lock_clones_source_and_is_held_during_clone(warm, shared_files):
    root, dest = warm.args
    lock_path = root / "land" / "itest.lock"
    source = root / "land" / "itest"

    def clone(src, target):
        assert (src, target) == (source, dest)
        assert shared_files.lock(lock_path, timeout=0) is None

    copy = Mock(side_effect=clone)
    assert warm(copy) is True
    copy.assert_called_once_with(source, dest)
    assert not shared_files.exists(dest / ".git" / "codeteam-prepared")
    token = shared_files.lock(lock_path, timeout=0)
    assert token is not None
    shared_files.unlock(token)


def test_prepared_mark_is_copied_to_destination_git_dir(warm, shared_files):
    root, dest = warm.args
    source = root / "land" / "itest"
    shared_files.write(source / ".git" / "codeteam-prepared", "prepared state\n")
    clone = Mock()
    assert warm(clone) is True
    assert shared_files.read_text(dest / ".git" / "codeteam-prepared") == "prepared state\n"
    clone.assert_called_once_with(source, dest)


def test_held_lock_skips_clone_without_blocking(warm, shared_files, monkeypatch):
    root, dest = warm.args
    source = root / "land" / "itest"
    shared_files.write(source / ".git" / "codeteam-prepared", "do not copy")
    lock_path = root / "land" / "itest.lock"
    clone = Mock()
    lock = shared_files.lock
    holder = lock(lock_path, timeout=0)

    def nonblocking(path, **options):
        assert options["timeout"] == 0, "warm_itest must not wait for the itest lock"
        return lock(path, **options)

    monkeypatch.setattr(shared_files, "lock", nonblocking)
    assert warm(clone) is False
    clone.assert_not_called()
    assert not shared_files.exists(dest / ".git" / "codeteam-prepared")
    shared_files.unlock(holder)


@pytest.mark.parametrize("land_exists", [True, False], ids=["missing-itest", "missing-land"])
def test_missing_source_skips_clone(tmp_path, land_exists, shared_files, worktree_history):
    root = tmp_path / "team"
    shared_files.ensure_folder(root / "land" if land_exists else root)
    dest = tmp_path / "dest"
    clone = Mock()
    assert warm_itest(root, dest, clone, files=shared_files, git_dir=worktree_history.git.git_dir,
                      copy=shared_files.copy_metadata_and_bytes) is False
    clone.assert_not_called()
    if not land_exists:
        assert not shared_files.exists(root / "land")
    assert not shared_files.exists(dest)
