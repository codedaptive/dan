# codechi:test rit
"""Contracts for resolving revisions to commit IDs: "@" is "" with no process run; every other revision is one
`git rev-parse --verify -q <revision>^{commit}`, its stripped stdout on exit 0, else ""."""

from pathlib import Path

import pytest




@pytest.mark.parametrize("revision,code,output,expected", [
    pytest.param("HEAD", 0, "  aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                 id="git-ref"),
    pytest.param("@", 0, "", "", id="at"),
    pytest.param("feature-", 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                 id="dash"),
    pytest.param("ytqvnllt", 1, "", "", id="change-id-shaped-unknown"),
])
def test_commit_of(commit_of_case, wire, revision, code, output, expected):

    root, calls, run, verify = commit_of_case(revision, code, output)
    assert wire(run).commit_of(root, revision) == expected
    assert [(Path(argv[0]).name, argv[1:]) for argv in calls] == ([] if revision == "@" else [("git", verify)])
