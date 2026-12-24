# codechi:test rit

import pytest


@pytest.fixture
def module():
    from dan.runtime.api_resume import branches
    return branches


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
            ("ls-remote", "--heads", "mirror"): [
                "mirror-sha\trefs/heads/release",
            ],
        }[args]

    read.calls = calls
    return read


def test_branch_refs_checked_out_ignores_other_worktree_lines(module, lines):
    checked_out, _, _ = module.branch_refs(lines, "origin")
    assert checked_out == {"main", "zone/cli"}


def test_branch_refs_parses_local_names_and_shas(module, lines):
    _, local, _ = module.branch_refs(lines, "origin")
    assert local == {"main": "local-one", "zone/cli": "local-two"}


def test_branch_refs_parses_remote_names_and_shas(module, lines):
    _, _, remote = module.branch_refs(lines, "origin")
    assert remote == {"main": "remote-one", "feature/topic": "remote-two"}


def test_branch_refs_reads_in_order(module, lines):
    module.branch_refs(lines, "origin")
    assert lines.calls == [
        ("worktree", "list", "--porcelain"),
        ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"),
        ("ls-remote", "--heads", "origin"),
    ]


@pytest.mark.parametrize("heads,remote,calls", [
    pytest.param("mirror", {"release": "mirror-sha"}, [("ls-remote", "--heads", "mirror")], id="named"),
    pytest.param("", {}, [], id="off"),
])
def test_branch_refs_target(module, lines, heads, remote, calls):
    _, _, actual = module.branch_refs(lines, heads)
    assert actual == remote
    assert lines.calls == [
        ("worktree", "list", "--porcelain"),
        ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"),
        *calls,
    ]
