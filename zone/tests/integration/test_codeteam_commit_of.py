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
    pytest.param("ytqvnlltkqmxrxyzwyknqvltkmxryzqw", "jj", 0,
                 "ytqvnlltkqmxrxyzwyknqvltkmxryzqw aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="change-id"),
    pytest.param("ytqvnllt", "jj", 0,
                 "ytqvnlltkqmxrxyzwyknqvltkmxryzqw aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="prefix"),
    pytest.param("@-", "jj", 0,
                 "ytqvnlltkqmxrxyzwyknqvltkmxryzqw aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="at-style"),
    pytest.param("zzzz", "jj", 1, "", "Revision `zzzz` doesn't exist", "", id="unknown"),
    pytest.param("ytqvnllt", "ccwuji", 0,
                 "a bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\n"
                 "b aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ytqvnlltkqmxrxyzwyknqvltkmxryzqw\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="ccwuji"),
    pytest.param("HEAD", "git", 0, "  aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="git-ref"),
    pytest.param("@", "no-config-at", 0, "", "", "", id="at-no-config"),
    pytest.param("ytqvnllt", "old-jj", 0, "", "", codeteam_jj.JjError, id="old-jj"),
    pytest.param("feature-", "git", 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="dash-no-config"),
    pytest.param("ytqvnllt", "no-jj-dir", 0, "", "", codeteam_jj.JjError, id="no-jj-dir"),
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
    version_call = [codeteam_jj.JJ, "--config", 'ui.editor="false"', "--version"]
    if history == "jj":
        assert calls[:3] == [version_call, version_call, [codeteam_jj.JJ, "--config", 'ui.editor="false"', *log]]
        if code:
            assert len(calls) == 4 and Path(calls[3][0]).name == "git" and calls[3][1:] == verify
        else:
            assert len(calls) == 3
    elif history == "old-jj":
        assert calls == [version_call]
    elif history in ("no-config-at", "no-jj-dir", "ccwuji-no-config", "bad-history"):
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
