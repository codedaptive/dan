"""The history facade against real mr, git and filesystem locks in a sandbox."""
import fcntl
import os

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
def test_setup_repo(tmp_path, mr_sandbox, verb):
    *_, make_repo = mr_sandbox
    repo = make_repo("Test", ("a",), ("integration", "zone/a"), content="base\n", remote="origin.git")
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
