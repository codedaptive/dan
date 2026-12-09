import subprocess

from codeteam_jj_folder_sparse import jj_folder_sparse
import pytest


@pytest.mark.parametrize("code,expected", [
    pytest.param(0, ("src", "docs"), id="ccwuji-no-jj-no-config"),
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

