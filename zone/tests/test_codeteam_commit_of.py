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
                 "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\n"
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ytqvnlltkqmxrxyzwyknqvltkmxryzqw\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="mr"),
    pytest.param("HEAD", "git", 0, "  aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n", "",
                 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", id="git-ref"),
    pytest.param("@", "no-config-at", 0, "", "", "", id="at-no-config"),
    pytest.param("ytqvnllt", "old-jj", 0, "", "", codeteam_jj.JjError, id="old-jj"),
])
def test_commit_of(tmp_path, monkeypatch, revision, history, code, output, stderr, expected):
    from codeteam_commit_of import commit_of

    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    if history == "mr":
        manifest = tmp_path / "team.toml"
        manifest.write_text('[land]\nhistory = "mr"\n')
        monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".git").mkdir()
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\n')
    calls = []
    log = ["log", "--no-graph", "-r", revision, "-T", 'change_id ++ " " ++ commit_id ++ "\\n"']
    refs = ["for-each-ref", "--format=%(objectname) %(trailers:key=Mortar-Change-Id,valueonly,separator=)",
            "refs/mortar/squash/"]
    verify = ["rev-parse", "--verify", "-q", f"{revision}^{{commit}}"]

    def run(argv, **kwargs):
        calls.append(list(argv))
        if argv == [codeteam_jj.JJ, "--config", 'ui.editor="false"', "--version"]:
            return SimpleNamespace(returncode=0, stdout="jj 0.40.0\n" if history == "old-jj" else "jj 0.47.1\n", stderr="")
        if argv == [codeteam_jj.JJ, "--config", 'ui.editor="false"', *log]:
            return SimpleNamespace(returncode=code, stdout=output, stderr=stderr)
        if Path(argv[0]).name == "git" and argv[1:] in (refs, verify):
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
    elif history == "no-config-at":
        assert calls == []
    elif history == "mr":
        assert len(calls) == 1 and Path(calls[0][0]).name == "git" and calls[0][1:] == refs
        assert all(Path(argv[0]).name != "jj" for argv in calls)
    else:
        assert len(calls) == 1 and Path(calls[0][0]).name == "git" and calls[0][1:] == verify
        assert all(Path(argv[0]).name != "jj" for argv in calls)
