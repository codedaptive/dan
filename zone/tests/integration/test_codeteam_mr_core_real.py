"""The history facade against real mr, git and filesystem locks in a sandbox."""
import fcntl
import os
import subprocess

import pytest

import codeteam_jj as jj


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("verb", [pytest.param("version", id="real-version")])
def test_mr_require_version(tmp_path, monkeypatch, verb):
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg-state"))
    assert jj.mr_require_version(tmp_path, config=tmp_path / "settings.toml") >= (0, 3, 0)


@pytest.mark.parametrize("verb", [pytest.param("init", id="real-init-and-repeat")])
def test_setup_repo(tmp_path, monkeypatch, verb):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg-state"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "mr"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    repo = tmp_path / "repo"
    repo.mkdir()
    commands = [
        ["git", "init", "--bare", str(tmp_path / "origin.git")],
        ["git", "init", "-b", "main", str(repo)],
        ["git", "-C", str(repo), "config", "user.name", "Test"],
        ["git", "-C", str(repo), "config", "user.email", "test@example.invalid"],
    ]
    for command in commands:
        subprocess.run(command, check=True, capture_output=True, text=True)
    (repo / "a").mkdir()
    (repo / "a" / "file").write_text("base\n")
    for args in (["add", "-A"], ["commit", "-m", "base"],
                 ["remote", "add", "origin", str(tmp_path / "origin.git")],
                 ["push", "origin", "main"], ["branch", "integration"], ["branch", "zone/a"]):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)
    options = {"config": tmp_path / "settings.toml", "base": "main", "integration": "integration", "zones": {"a": ["a"]}}
    assert jj.setup_repo(repo, **options) is True
    assert (repo / ".git" / "mortar" / "config.json").is_file()
    assert jj.setup_repo(repo, **options) is False


@pytest.mark.parametrize("history,state,lock_dir", [
    pytest.param("mr", ".git", ".git", id="mr-git-lock"),
    pytest.param("jj", ".jj", ".jj", id="jj-lock"),
    pytest.param("jj", ".git", None, id="jj-refuses-without-jj"),
])
def test_zit_lock(tmp_path, monkeypatch, history, state, lock_dir):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / state).mkdir()
    if lock_dir is None:
        with pytest.raises(jj.JjError):
            with jj.zit_lock(tmp_path, "a"):
                pytest.fail("lock accepted a non-jj repo")
        return
    path = tmp_path / lock_dir / "codeteam-zit-a.lock"
    with jj.zit_lock(tmp_path, "a"):
        with path.open("a") as other:
            with pytest.raises(BlockingIOError):
                fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    with path.open("a") as other:
        fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(other.fileno(), fcntl.LOCK_UN)
