"""The history facade against real ccwuji, git and filesystem locks in a sandbox."""
import fcntl
import os

import pytest

import codeteam_jj as jj
from conftest import CCWUJI


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("verb", [pytest.param("version", id="real-version")])
def test_ccwuji_require_version(tmp_path, monkeypatch, ccwuji_sandbox, verb):
    monkeypatch.setattr(jj, "CCWUJI", CCWUJI, raising=False)
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg-state"))
    *_, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), ("integration",))
    assert jj.ccwuji_require_version(repo, config=tmp_path / "settings.toml") >= jj.CCWUJI_MIN_VERSION


@pytest.mark.parametrize("foreign_hook", [
    pytest.param(False, id="real-init-and-repeat"),
    pytest.param(True, id="real-foreign-hook-refused"),
])
def test_setup_repo(tmp_path, ccwuji_sandbox, foreign_hook):
    config, *_, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), ("integration", "zone/a"), content="base\n", remote="origin.git")
    exclude = repo / ".git" / "info" / "exclude"
    exclude.write_text("existing\n")
    hooks = repo / ".git" / "hooks"
    before = set(hooks.iterdir())
    if foreign_hook:
        for name in ("pre-push", "reference-transaction"):
            hook = hooks / name
            hook.write_text("#!/bin/sh\nexit 0\n")
            hook.chmod(0o755)
    options = {"config": config, "base": "main", "integration": "integration", "zones": {"a": ["a"]}}
    if foreign_hook:
        with pytest.raises(jj.JjError) as caught:
            jj.setup_repo(repo, **options)
        assert any(name in str(caught.value) for name in ("pre-push", "reference-transaction"))
        assert caught.value.answer is not None
        assert exclude.read_text() == "existing\n"
    else:
        assert jj.setup_repo(repo, **options) is True
        assert (repo / ".git" / "wuji" / "config.json").is_file()
        assert any(path.is_file() and os.access(path, os.X_OK) for path in set(hooks.iterdir()) - before)
        assert jj.setup_repo(repo, **options) is False
        assert exclude.read_text().splitlines() == ["existing", "/.test-record*"]


@pytest.mark.parametrize("history,state,lock_dir", [
    pytest.param("ccwuji", ".git", ".git", id="ccwuji-git-lock"),
])
def test_zit_lock(tmp_path, monkeypatch, history, state, lock_dir):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / state).mkdir()
    path = tmp_path / lock_dir / "codeteam-zit-a.lock"
    with jj.zit_lock(tmp_path, "a"):
        with path.open("a") as other:
            with pytest.raises(BlockingIOError):
                fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    with path.open("a") as other:
        fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(other.fileno(), fcntl.LOCK_UN)
