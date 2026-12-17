# codechi:test zit
"""Read the commits a landing lacks from an in-memory repository (D559)."""
from functools import partial

import pytest

from dan.integration.unlanded_commits import unlanded_commits


@pytest.fixture
def repo(tmp_path, worktree_history):
    root = str(tmp_path)
    git = worktree_history.git
    git.init(root)
    worktree_history.commit(root, "base", "base")
    git.create_branch(root, "landing", "HEAD")
    return root, git, partial(worktree_history.commit, root), partial(unlanded_commits, proc=worktree_history.proc)


def test_the_trees_own_commits_newest_first(repo):
    root, git, commit, commits = repo
    first, second = commit("one", "one"), commit("two", "two")
    assert commits(root, "landing") == [second, first]


def test_commits_already_on_landing_are_left_out(repo):
    root, git, commit, commits = repo
    first = commit("one", "one")
    second = commit("two", "two")
    git.update_ref(root, "refs/heads/landing", first)
    assert commits(root, "landing") == [second]


def test_a_merged_branchs_commits_count_and_the_merge_does_not(repo):
    root, git, commit, commits = repo
    git.create_branch(root, "host", "HEAD")
    git.checkout(root, "host")
    hosts = commit("host", "host")
    git.checkout(root, "main")
    own = commit("own", "own")
    git.merge(root, "host")
    assert sorted(commits(root, "landing")) == sorted([own, hosts])


def test_a_detached_head_is_read_where_it_stands(repo):
    root, git, commit, commits = repo
    first = commit("one", "one")
    commit("two", "two")
    git.checkout(root, first, detached=True)
    assert commits(root, "landing") == [first]


def test_no_tree_or_a_gone_one_holds_nothing(repo):
    root, git, commit, commits = repo
    commit("one", "one")
    assert commits(None, "landing") == []
    assert commits("", "landing") == []
    assert commits(root + "-gone", "landing") == []
