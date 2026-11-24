import json
import os

import pytest


@pytest.mark.parametrize("source", [
    pytest.param("global-gitconfig", id="global-gitconfig"),
    pytest.param("xdg-config", id="xdg-config"),
    pytest.param("config-env", id="config-env"),
    pytest.param("global-env", id="global-env"),
    pytest.param("template-env", id="template-env"),
])
def test_pinned_git_commit_unsigned(pinned_git, tmp_path, monkeypatch, source):
    for name in list(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)

    outer_home = tmp_path / "outer-home"
    outer_xdg = tmp_path / "outer-xdg"
    outer_home.mkdir()
    outer_xdg.mkdir()
    monkeypatch.setenv("HOME", str(outer_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(outer_xdg))

    hook_dir = tmp_path / "hostile-hooks"
    hook_dir.mkdir()
    hook = hook_dir / "pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    missing_gpg = tmp_path / "missing-gpg"
    hostile_config = (
        '[commit]\n    gpgsign = true\n'
        f'[gpg]\n    program = {json.dumps(str(missing_gpg))}\n'
        f'[core]\n    hooksPath = {json.dumps(str(hook_dir))}\n'
    )

    if source == "global-gitconfig":
        (outer_home / ".gitconfig").write_text(hostile_config)
    elif source == "xdg-config":
        (outer_xdg / "git").mkdir()
        (outer_xdg / "git" / "config").write_text(hostile_config)
    elif source == "config-env":
        monkeypatch.setenv("GIT_CONFIG_COUNT", "2")
        monkeypatch.setenv("GIT_CONFIG_KEY_0", "commit.gpgsign")
        monkeypatch.setenv("GIT_CONFIG_VALUE_0", "true")
        monkeypatch.setenv("GIT_CONFIG_KEY_1", "gpg.program")
        monkeypatch.setenv("GIT_CONFIG_VALUE_1", str(missing_gpg))
    elif source == "global-env":
        config = tmp_path / "hostile-gitconfig"
        config.write_text(hostile_config)
        monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    else:
        template = tmp_path / "hostile-template"
        (template / "hooks").mkdir(parents=True)
        template_hook = template / "hooks" / "pre-commit"
        template_hook.write_text("#!/bin/sh\nexit 1\n")
        template_hook.chmod(0o755)
        monkeypatch.setenv("GIT_TEMPLATE_DIR", str(template))

    repo = tmp_path / "repo"
    repo.mkdir()
    pinned_git(repo, "init")
    (repo / "file.txt").write_text("content\n")
    pinned_git(repo, "add", "file.txt")
    pinned_git(repo, "commit", "-m", "initial")
    commit = pinned_git(repo, "cat-file", "commit", "HEAD")
    assert b"\n\ninitial\n" in commit
    assert b"gpgsig" not in commit
