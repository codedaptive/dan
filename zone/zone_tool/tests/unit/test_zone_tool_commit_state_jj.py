import os
import subprocess

import pytest

from zone_tool.commit_state import commit_state

SHA = "1234567890abcdef"


@pytest.fixture
def setup_state(patch_zt, tmp_path):
    def setup(sparse, status="", status_z="", untracked="", no_head=False):
        calls, sparse_calls = [], []

        def fake_git(*args, cwd):
            calls.append((args, cwd))
            if args == ("rev-parse", "--verify", "HEAD^{commit}"):
                if no_head:
                    raise subprocess.CalledProcessError(128, args)
                return SHA + "\n"
            if args == ("status", "--porcelain", "--untracked-files=no"):
                return status
            if args == ("status", "--porcelain", "-z", "--no-renames", "--untracked-files=no"):
                return status_z
            if args == ("ls-files", "--others", "--exclude-standard", "-z"):
                return untracked
            raise AssertionError(f"unexpected git call: {args}")

        def fake_sparse(root, environ):
            sparse_calls.append((root, environ))
            return sparse

        patch_zt("git", fake_git)
        patch_zt("jj_folder_sparse", fake_sparse)
        return tmp_path, calls, sparse_calls
    return setup


def test_plain_git_keeps_verdict_and_existing_calls(setup_state):
    root, calls, _ = setup_state(None, " D docs/b.txt\n", " D docs/b.txt\0", "cargo-target/debug/out\0")
    assert commit_state(root) == (SHA, False)
    assert calls == [
        (("rev-parse", "--verify", "HEAD^{commit}"), root),
        (("status", "--porcelain", "--untracked-files=no"), root),
        (("ls-files", "--others", "--exclude-standard", "-z"), root),
    ]


def test_no_head_is_dirty_without_jj_query(setup_state):
    root, calls, sparse_calls = setup_state(("src",), no_head=True)
    assert commit_state(root) == (None, False)
    assert calls == [(("rev-parse", "--verify", "HEAD^{commit}"), root)]
    assert sparse_calls == []


def test_sparse_query_receives_root_and_environment(setup_state):
    root, _, sparse_calls = setup_state((".",))
    assert commit_state(root) == (SHA, True)
    assert len(sparse_calls) == 1
    assert sparse_calls[0][0] == root
    assert sparse_calls[0][1] is os.environ
