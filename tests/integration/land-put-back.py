#!/opt/homebrew/bin/python3 -u
"""Recover abandoned landing-set merges with real Git; preserve other work unchanged."""

import sys

import pytest


def test_set_merge_returns_to_own_branch_without_partner_docs(put_back_merge):
    case = put_back_merge
    rec, tree = case.left_on_merge("merge")
    merge = case.sh("git rev-parse HEAD", tree)
    assert case.on_branch(tree) is None
    assert case.sh("git rev-parse HEAD^1", tree) == rec["tip"]
    said = case.put_back(rec)
    assert case.on_branch(tree) == "wo/z/w1"
    assert case.sh("git rev-parse HEAD", tree) == rec["tip"]
    assert not (tree / "docs" / "lane.md").exists()
    assert all(token in said for token in ("w1", merge[:10], "wo/z/w1", rec["tip"][:10]))


def test_detached_own_tip_returns_to_branch(put_back_merge):
    case = put_back_merge
    rec, tree = case.left_on_merge("detached-tip")
    case.sh(f"git checkout -q --detach {rec['tip']}", tree)
    case.put_back(rec)
    assert case.on_branch(tree) == "wo/z/w1"


def test_tracked_change_is_kept_without_checkout(put_back_merge):
    case = put_back_merge
    rec, tree = case.left_on_merge("tracked-change")
    (tree / "code.txt").write_text("changed\n")
    said = case.put_back(rec)
    assert case.on_branch(tree) is None
    assert (tree / "code.txt").read_text() == "changed\n"
    assert said == ""


def test_commit_on_top_is_kept_detached(put_back_merge):
    case = put_back_merge
    rec, tree = case.left_on_merge("commit-on-top")
    case.sh("echo more > more.txt && git add -A && git commit -qm 'work on the detached head'", tree)
    top = case.sh("git rev-parse HEAD", tree)
    said = case.put_back(rec)
    assert case.on_branch(tree) is None
    assert case.sh("git rev-parse HEAD", tree) == top
    assert said == ""


def test_moved_branch_is_not_checked_out(put_back_merge):
    case = put_back_merge
    rec, tree = case.left_on_merge("branch-moved")
    case.sh("git branch -f wo/z/w1 HEAD^2", tree)
    assert case.put_back(rec) == ""
    assert case.on_branch(tree) is None


def test_tree_already_on_branch_is_untouched(put_back_merge):
    case = put_back_merge
    rec, tree = case.left_on_merge("on-branch")
    case.sh("git checkout -q wo/z/w1", tree)
    assert case.put_back(rec) == ""
    assert case.on_branch(tree) == "wo/z/w1"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", *sys.argv[1:]]))
