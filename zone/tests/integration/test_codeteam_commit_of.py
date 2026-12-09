"""Contracts for resolving revisions to commit IDs."""

import os
from pathlib import Path

import pytest

import codeteam_jj


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("revision,history,code,output,stderr,expected", [
    pytest.param("ytqvnllt", "ccwuji", 0,
                 "a bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\n"
                 "b aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ytqvnlltkqmxrxyzwyknqvltkmxryzqw\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="ccwuji"),
    pytest.param("HEAD", "git", 0, "  aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="git-ref"),
    pytest.param("@", "no-config-at", 0, "", "", "", id="at-no-config"),
    pytest.param("feature-", "git", 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="dash-no-config"),
    pytest.param("ytqvnllt", "ccwuji-no-jj", 0,
                 "a aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ytqvnlltkqmxrxyzwyknqvltkmxryzqw\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="no-jj-dir-ccwuji"),
    pytest.param("ytqvnllt", "ccwuji-no-config", 0, "", "", codeteam_jj.JjError, id="no-config-file"),
    pytest.param("ytqvnllt", "bad-history", 0, "", "", codeteam_jj.JjError, id="bad-history"),
    pytest.param("ytqvnllt", "ccwuji-no-squash", 0,
                 "a bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\n", "", "",
                 id="ccwuji-no-squash"),
])
def test_commit_of(commit_of_case, revision, history, code, output, stderr, expected):
    from codeteam_commit_of import commit_of

    tmp_path, calls, run, selected_config, log, refs, verify = commit_of_case(revision, history, code, output, stderr)
    if isinstance(expected, type):
        with pytest.raises(expected):
            commit_of(tmp_path, revision, config=selected_config, run=run)
    else:
        assert commit_of(tmp_path, revision, config=selected_config, run=run) == expected
    if history in ("no-config-at", "ccwuji-no-config", "bad-history"):
        assert calls == []
    elif history in ("ccwuji", "ccwuji-no-jj", "ccwuji-no-squash"):
        assert len(calls) == (2 if history == "ccwuji-no-squash" else 1)
        assert Path(calls[0][0]).name == "git" and calls[0][1:] == refs
        if history == "ccwuji-no-squash":
            assert Path(calls[1][0]).name == "git" and calls[1][1:] == verify
        assert all(Path(argv[0]).name != "jj" for argv in calls)
    else:
        assert len(calls) == 1 and Path(calls[0][0]).name == "git" and calls[0][1:] == verify
        assert all(Path(argv[0]).name != "jj" for argv in calls)
