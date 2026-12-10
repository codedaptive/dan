"""Contracts for resolving revisions to commit IDs: "@" is "" with no process run; every other revision is one
`git rev-parse --verify -q <revision>^{commit}`, its stripped stdout on exit 0, else ""."""

import os
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("revision,code,output,expected", [
    pytest.param("HEAD", 0, "  aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                 id="git-ref"),
    pytest.param("@", 0, "", "", id="at"),
    pytest.param("feature-", 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                 id="dash"),
    pytest.param("ytqvnllt", 1, "", "", id="change-id-shaped-unknown"),
])
def test_commit_of(commit_of_case, revision, code, output, expected):
    from codeteam_commit_of import commit_of

    root, calls, run, verify = commit_of_case(revision, code, output)
    assert commit_of(root, revision, run=run) == expected
    assert [(Path(argv[0]).name, argv[1:]) for argv in calls] == ([] if revision == "@" else [("git", verify)])
