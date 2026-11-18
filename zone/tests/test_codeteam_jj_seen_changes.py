import importlib
from pathlib import Path
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def seen_changes(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    return importlib.import_module("codeteam_jj_seen_changes").jj_seen_changes


def test_git_status_call_and_result(seen_changes):
    root = object()
    git = Mock(return_value=" M src/a.txt\0")

    assert seen_changes(root, ("src",), ["src/new.txt"], git) == (
        ["src/a.txt"], ["src/new.txt"]
    )
    git.assert_called_once_with(
        "status", "--porcelain", "-z", "--no-renames", "--untracked-files=no", cwd=root
    )


def test_deletion_outside_sparse_is_dropped(seen_changes):
    git = Mock(return_value=" D docs/b.txt\0")

    assert seen_changes(object(), ("src",), [], git) == ([], [])


def test_change_inside_sparse_is_kept(seen_changes):
    git = Mock(return_value=" M src/a.txt\0 D docs/b.txt\0")

    assert seen_changes(object(), ("src",), [], git) == (["src/a.txt"], [])


def test_tracked_path_with_spaces_stays_whole(seen_changes):
    git = Mock(return_value=" M src/a b.txt\0")

    assert seen_changes(object(), ("src",), [], git) == (["src/a b.txt"], [])


def test_root_sparse_keeps_tracked_cargo_target(seen_changes):
    git = Mock(return_value=" M cargo-target/x\0")

    assert seen_changes(object(), (".",), [], git) == (["cargo-target/x"], [])


def test_untracked_paths_are_filtered_by_sparse_and_cargo_target(seen_changes):
    git = Mock(return_value="")

    assert seen_changes(
        object(), ("src",), ["cargo-target/debug/out", "src/new.txt", "", "docs/x"], git
    ) == ([], ["src/new.txt"])


def test_root_sparse_still_excludes_untracked_cargo_target(seen_changes):
    git = Mock(return_value="")

    assert seen_changes(
        object(), (".",), ["cargo-target/debug/out", "src/new.txt", "", "docs/x"], git
    ) == ([], ["src/new.txt", "docs/x"])


def test_empty_status_has_no_tracked_changes(seen_changes):
    git = Mock(return_value="")

    assert seen_changes(object(), ("src",), [], git) == ([], [])


def test_paths_preserve_input_order_and_ignore_empty_status_tokens(seen_changes):
    git = Mock(return_value=" M src/z.txt\0\0 D docs/x\0 A src/a.txt\0")

    assert seen_changes(
        object(), ("src",), ["src/z-new", "docs/x", "src/a-new"], git
    ) == (["src/z.txt", "src/a.txt"], ["src/z-new", "src/a-new"])
