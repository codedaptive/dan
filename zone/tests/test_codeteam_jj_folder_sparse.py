import subprocess
from unittest.mock import Mock

import pytest

import codeteam_jj
from codeteam_jj_folder_sparse import jj_folder_sparse
from dan.model.errors import JjError


@pytest.mark.parametrize("code,expected", [
    pytest.param(0, ("src", "docs"), id="ccwuji-git-lists"),
    pytest.param(1, None, id="ccwuji-git-fails"),
])
def test_jj_folder_sparse(tmp_path, monkeypatch, code, expected):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    environ = {"CODETEAM_MANIFEST": str(manifest)}
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, code, "src/\n docs/ \n", "failed" if code else "")

    assert jj_folder_sparse(tmp_path, environ, run=run) == expected
    assert len(calls) == 1
    assert calls[0][0].split("/")[-1] == "git"
    assert calls[0][1:] == ["sparse-checkout", "list"]


def test_refused_history_skips_sparse_list(monkeypatch):
    history = Mock(side_effect=JjError("history refused"))
    monkeypatch.setattr(codeteam_jj, "codeteam_jj_history", history)
    assert jj_folder_sparse("/virtual", {}, run=pytest.fail) is None
    history.assert_called_once_with({})
