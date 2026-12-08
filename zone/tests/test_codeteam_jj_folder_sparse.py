import subprocess

from codeteam_jj_folder_sparse import jj_folder_sparse
import pytest


@pytest.mark.parametrize("history,code,expected", [
    pytest.param("ccwuji", 0, ("src", "docs"), id="ccwuji-no-jj-no-config"),
    pytest.param("ccwuji", 1, None, id="ccwuji-git-fails"),
    pytest.param("jj", 0, None, id="jj-no-jj"),
])
def test_jj_folder_sparse(tmp_path, monkeypatch, history, code, expected):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    environ = {"CODETEAM_MANIFEST": str(manifest)}
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, code, "src/\n docs/ \n", "failed" if code else "")

    assert jj_folder_sparse(tmp_path, environ, run=run) == expected
    if history == "ccwuji":
        assert len(calls) == 1
        assert calls[0][0].split("/")[-1] == "git"
        assert calls[0][1:] == ["sparse-checkout", "list"]
    else:
        assert calls == []


def test_returns_none_without_running(tmp_path):
    (tmp_path / ".jj").mkdir()
    config = {}
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    assert jj_folder_sparse(tmp_path, config, run=run) is None
    assert calls == []
