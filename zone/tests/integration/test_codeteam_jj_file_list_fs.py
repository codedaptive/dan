import os
from pathlib import Path
import subprocess

import pytest

import codeteam_jj as jj


JJ = "/opt/homebrew/bin/jj"
GIT = "/opt/homebrew/bin/git"
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration group only"
)


@pytest.fixture
def isolated_config(tmp_path, monkeypatch):
    for key in list(os.environ):
        monkeypatch.delenv(key)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n')
    monkeypatch.setenv("JJ_CONFIG", str(config))
    return config


@pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed")
@pytest.mark.parametrize("filesets,expected", [
    pytest.param((), ["a b.txt", "café.txt", "z.md"], id="whole-revision"),
    pytest.param(('root-glob:\"*.txt\"',), ["a b.txt", "café.txt"], id="root-glob"),
])
def test_file_list_real_revision_without_snapshot(tmp_path, isolated_config, filesets, expected):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run([JJ, "git", "init", str(repo)], check=True, capture_output=True, text=True)
    for name in ("a b.txt", "café.txt", "z.md"):
        (repo / name).write_text("tracked\n")
    subprocess.run([JJ, "status"], cwd=repo, check=True, capture_output=True, text=True)
    (repo / "new.txt").write_text("not snapshotted\n")

    assert jj.file_list(repo, "@", config=isolated_config, filesets=filesets) == expected


@pytest.mark.skipif(not Path(GIT).is_file(), reason="git is not installed")
def test_file_list_real_ccwuji_revision(tmp_path, monkeypatch, isolated_config):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run([GIT, "init", str(repo)], check=True, capture_output=True, text=True)
    for name in ("a b.txt", "café.txt", "z.md"):
        (repo / name).write_text("tracked\n")
    subprocess.run([GIT, "add", "."], cwd=repo, check=True, capture_output=True, text=True)
    subprocess.run([GIT, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "base"],
                   cwd=repo, check=True, capture_output=True, text=True)

    assert jj.file_list(repo, "HEAD", config=isolated_config) == ["a b.txt", "café.txt", "z.md"]
    with pytest.raises(jj.JjError, match="fileset"):
        jj.file_list(repo, "HEAD", config=isolated_config, filesets=('root-glob:\"*.txt\"',))
