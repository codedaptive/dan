import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
SHA = "1234567890abcdef"


@pytest.fixture
def zt():
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader("zone_tool_commit_state_jj", str(ROOT / "bin" / "zone-tool"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = previous


@pytest.fixture
def setup_state(zt, monkeypatch, tmp_path):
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

        monkeypatch.setattr(zt, "git", fake_git)
        monkeypatch.setattr(zt, "jj_folder_sparse", fake_sparse, raising=False)
        return tmp_path, calls, sparse_calls
    return setup


def test_sparse_deletion_and_cargo_output_are_clean(zt, setup_state):
    root, _, _ = setup_state(("src",), " D docs/b.txt\n", " D docs/b.txt\0", "cargo-target/debug/out\0")
    assert zt.commit_state(root) == (SHA, True)


def test_tracked_change_inside_sparse_is_dirty(zt, setup_state):
    root, _, _ = setup_state(("src",), " D docs/b.txt\n M src/a.txt\n", " D docs/b.txt\0 M src/a.txt\0")
    assert zt.commit_state(root) == (SHA, False)


def test_untracked_change_inside_sparse_is_dirty(zt, setup_state):
    root, _, _ = setup_state(("src",), untracked="src/new.txt\0")
    assert zt.commit_state(root) == (SHA, False)


def test_untracked_cargo_is_ignored_even_in_full_sparse(zt, setup_state):
    root, _, _ = setup_state((".",), untracked="cargo-target/debug/out\0")
    assert zt.commit_state(root) == (SHA, True)


def test_tracked_cargo_is_not_ignored(zt, setup_state):
    root, _, _ = setup_state((".",), " M cargo-target/x\n", " M cargo-target/x\0")
    assert zt.commit_state(root) == (SHA, False)


def test_plain_git_keeps_verdict_and_existing_calls(zt, setup_state):
    root, calls, _ = setup_state(None, " D docs/b.txt\n", " D docs/b.txt\0", "cargo-target/debug/out\0")
    assert zt.commit_state(root) == (SHA, False)
    assert calls == [
        (("rev-parse", "--verify", "HEAD^{commit}"), root),
        (("status", "--porcelain", "--untracked-files=no"), root),
        (("ls-files", "--others", "--exclude-standard", "-z"), root),
    ]


@pytest.mark.parametrize("sparse", [None, (".",)])
def test_existing_untracked_skips_in_both_modes(zt, setup_state, sparse):
    root, _, _ = setup_state(sparse, untracked=".test-record.json\0.test-record-extra.log\0.ledger.md\0.ledger-closed\0.comment-review\0.codegraph/.gitignore\0")
    assert zt.commit_state(root) == (SHA, True)


def test_no_head_is_dirty_without_jj_query(zt, setup_state):
    root, calls, sparse_calls = setup_state(("src",), no_head=True)
    assert zt.commit_state(root) == (None, False)
    assert calls == [(("rev-parse", "--verify", "HEAD^{commit}"), root)]
    assert sparse_calls == []


def test_sparse_query_receives_root_and_environment(zt, setup_state):
    root, _, sparse_calls = setup_state((".",))
    assert zt.commit_state(root) == (SHA, True)
    assert len(sparse_calls) == 1
    assert sparse_calls[0][0] == root
    assert sparse_calls[0][1] is os.environ
