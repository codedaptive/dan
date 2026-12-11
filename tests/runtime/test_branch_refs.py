from types import SimpleNamespace

import pytest


@pytest.fixture
def module(load_session_module):
    return load_session_module("branch_refs", SimpleNamespace())


@pytest.fixture
def lines():
    calls = []

    def read(*args):
        calls.append(args)
        return {
            ("worktree", "list", "--porcelain"): [
                "worktree /scratch/one", "HEAD abc", "branch refs/heads/main",
                "", "worktree /scratch/two", "branch refs/heads/zone/cli", "detached",
            ],
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"): [
                "local-one main", "local-two zone/cli",
            ],
            ("ls-remote", "--heads", "origin"): [
                "remote-one\trefs/heads/main", "remote-two refs/heads/feature/topic",
            ],
        }[args]

    read.calls = calls
    return read


def test_branch_refs_checked_out_ignores_other_worktree_lines(module, lines):
    checked_out, _, _ = module.branch_refs(lines)
    assert checked_out == {"main", "zone/cli"}


def test_branch_refs_parses_local_names_and_shas(module, lines):
    _, local, _ = module.branch_refs(lines)
    assert local == {"main": "local-one", "zone/cli": "local-two"}


def test_branch_refs_parses_remote_names_and_shas(module, lines):
    _, _, remote = module.branch_refs(lines)
    assert remote == {"main": "remote-one", "feature/topic": "remote-two"}


def test_branch_refs_reads_in_order(module, lines):
    module.branch_refs(lines)
    assert lines.calls == [
        ("worktree", "list", "--porcelain"),
        ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"),
        ("ls-remote", "--heads", "origin"),
    ]
