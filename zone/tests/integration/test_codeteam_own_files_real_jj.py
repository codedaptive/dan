import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from codeteam_own_files import codeteam_own_files
from test_codeteam_own_files import A, B, C, L, Z


pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                       reason="integration group only"),
]


@pytest.mark.parametrize("record,has_jj,revset,run_result,expected_report", [
    (*case, None, None) for case in [
    ({"bookmark": "zone/shared"}, True, "::@ ~ ::(zone/shared)"),
    ({"bookmark": "zone/shared", "merge_parents": [A, B]}, True,
     "::@ ~ ::(zone/shared|aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa|bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb)"),
    ({"bookmark": "zone/shared", "joined": True, "zone_boundary": Z, "base": C, "merge_parents": [L, B]}, True,
     "::@ ~ ::(eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee|bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb)"),
    ({"bookmark": "zone/shared", "joined": True, "base": C, "merge_parents": [L, B]}, True,
     "::@ ~ ::(cccccccccccccccccccccccccccccccccccccccc|bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb)"),
    ({"bookmark": "zone/shared"}, False, None),
]] + [
    ({"bookmark": "zone/shared"}, True, "::@ ~ ::(zone/shared)",
     SimpleNamespace(returncode=1, stdout="", stderr="boom\nmore"), "jj log exited 1: boom"),
], ids=["before-join", "before-join-parents", "joined-boundary", "joined-base", "no-jj", "jj-log-failed"])
def test_codeteam_own_files(tmp_path, record, has_jj, revset, run_result, expected_report):
    if has_jj:
        (tmp_path / ".jj").mkdir()
    run = Mock(return_value=run_result or SimpleNamespace(returncode=0, stdout="b.txt\na.txt\n\nb.txt\n"))
    report = Mock()
    result = codeteam_own_files(tmp_path, record, timeout=30, report=report, run=run)
    if revset is None:
        assert result is None
        run.assert_not_called()
        report.assert_called_once()
        assert isinstance(report.call_args.args[0], str)
        assert len(report.call_args.args[0].splitlines()) == 1
    else:
        run.assert_called_once_with(
            ["jj", "log", "-R", str(tmp_path), "--no-graph", "-r", revset,
             "-T", 'self.diff().files().map(|e| e.path() ++ "\\n").join("")'],
            cwd=tmp_path, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30,
        )
        if expected_report is None:
            assert result == ["a.txt", "b.txt"]
            report.assert_not_called()
        else:
            assert result is None
            report.assert_called_once_with(expected_report)


@pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed")
def test_codeteam_own_files_real_jj(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_")):
            monkeypatch.delenv(key)
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "Test User"\nemail = "test@example.invalid"\n')
    monkeypatch.setenv("JJ_CONFIG", str(config))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PATH", "/opt/homebrew/bin:" + os.environ.get("PATH", ""))
    tree = tmp_path / "repo"
    tree.mkdir()

    def jj(*args):
        result = subprocess.run(["jj", "--no-pager", *args], cwd=tree,
                                capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                timeout=30, check=True)
        return result.stdout.strip()

    jj("git", "init", ".")
    jj("describe", "-m", "base")
    jj("bookmark", "create", "zone/shared", "-r", "@")
    base = jj("log", "--no-graph", "-r", "@", "-T", "commit_id")
    jj("new", base)
    (tree / "own.txt").write_text("own\n")
    own = jj("log", "--no-graph", "-r", "@", "-T", "commit_id")
    jj("new", base)
    (tree / "partner.txt").write_text("partner\n")
    partner = jj("log", "--no-graph", "-r", "@", "-T", "commit_id")
    jj("new", own, partner)
    (tree / "edited.txt").write_text("edited\n")

    record = {"bookmark": "zone/shared", "merge_parents": [base, partner]}
    assert codeteam_own_files(tree, record, timeout=30) == ["edited.txt", "own.txt"]
