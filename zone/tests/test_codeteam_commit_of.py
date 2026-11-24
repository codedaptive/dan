"""Contracts for resolving revisions to commit IDs."""

from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam_jj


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
    pytest.param("yt", "jj", 1, "", "Change ID prefix `yt` is ambiguous", "", id="ambiguous-prefix"),
    pytest.param("ytqvnllt", "mr", 0,
                 "a bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\n"
                 "b aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ytqvnlltkqmxrxyzwyknqvltkmxryzqw\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="mr"),
    pytest.param("HEAD", "git", 0, "  aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="git-ref"),
    pytest.param("@", "no-config-at", 0, "", "", "", id="at-no-config"),
    pytest.param("ytqvnllt", "old-jj", 0, "", "", codeteam_jj.JjError, id="old-jj"),
    pytest.param("feature-", "git", 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="dash-no-config"),
    pytest.param("ytqvnllt", "no-jj-dir", 0, "", "", codeteam_jj.JjError, id="no-jj-dir"),
    pytest.param("ytqvnllt", "mr-no-jj", 0,
                 "a aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ytqvnlltkqmxrxyzwyknqvltkmxryzqw\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="no-jj-dir-mr"),
    pytest.param("ytqvnllt", "mr-no-config", 0, "", "", codeteam_jj.JjError, id="no-config-file"),
    pytest.param("ytqvnllt", "bad-history", 0, "", "", codeteam_jj.JjError, id="bad-history"),
    pytest.param("ytqvnllt", "mr-no-squash", 0,
                 "a bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\n", "", "",
                 id="mr-no-squash"),
])
def test_commit_of(tmp_path, monkeypatch, revision, history, code, output, stderr, expected):
    from codeteam_commit_of import commit_of

    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    if history.startswith("mr") or history == "bad-history":
        manifest = tmp_path / "team.toml"
        manifest.write_text('[land]\nhistory = "svn"\n' if history == "bad-history" else '[land]\nhistory = "mr"\n')
        monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    if history not in ("no-jj-dir", "mr-no-jj"):
        (tmp_path / ".jj").mkdir()
    (tmp_path / ".git").mkdir()
    config = tmp_path / "jj.toml"
    if history != "mr-no-config":
        config.write_text('[user]\nname = "test"\n')
    calls = []
    log = ["log", "--no-graph", "-r", revision, "-T", 'change_id ++ " " ++ commit_id ++ "\\n"']
    refs = ["for-each-ref",
            "--format=%(refname:lstrip=3) %(objectname) %(trailers:key=Mortar-Change-Id,valueonly,separator=)",
            "refs/mortar/squash/"]
    verify = ["rev-parse", "--verify", "-q", f"{revision}^{{commit}}"]

    def run(argv, **kwargs):
        calls.append(list(argv))
        if argv == [codeteam_jj.JJ, "--config", 'ui.editor="false"', "--version"]:
            return SimpleNamespace(returncode=0, stdout="jj 0.40.0\n" if history == "old-jj" else "jj 0.47.1\n", stderr="")
        if argv == [codeteam_jj.JJ, "--config", 'ui.editor="false"', *log]:
            return SimpleNamespace(returncode=code, stdout=output, stderr=stderr)
        if Path(argv[0]).name == "git" and argv[1:] in (refs, verify):
            if history == "mr-no-squash" and argv[1:] == verify:
                return SimpleNamespace(returncode=1, stdout="", stderr="")
            return SimpleNamespace(returncode=code, stdout=output, stderr=stderr)
        pytest.fail(f"unexpected process: {argv}")

    selected_config = None if history in ("git", "no-config-at") else config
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
    elif history in ("no-config-at", "no-jj-dir", "mr-no-config", "bad-history"):
        assert calls == []
    elif history in ("mr", "mr-no-jj", "mr-no-squash"):
        assert len(calls) == (2 if history == "mr-no-squash" else 1)
        assert Path(calls[0][0]).name == "git" and calls[0][1:] == refs
        if history == "mr-no-squash":
            assert Path(calls[1][0]).name == "git" and calls[1][1:] == verify
        assert all(Path(argv[0]).name != "jj" for argv in calls)
    else:
        assert len(calls) == 1 and Path(calls[0][0]).name == "git" and calls[0][1:] == verify
        assert all(Path(argv[0]).name != "jj" for argv in calls)
