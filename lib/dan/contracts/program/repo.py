"""Session templates and private working copies for the Git, Wuji and Jin contracts."""
import os
import shutil
import subprocess

import pytest


def executable(name):
    path = shutil.which(name)
    if not path:
        pytest.skip(f"{name} is not installed")
    return path


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def isolate(tmp_path, monkeypatch):
    for name in list(os.environ):
        if name.startswith("GIT_") or name == "ZONE_CCJIN":
            monkeypatch.delenv(name)
    for name in ("HOME", "XDG_STATE_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        monkeypatch.setenv(name, str(tmp_path / name))
    (tmp_path / "HOME").mkdir()
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("CCJIN_MOOT", "0")
    monkeypatch.setenv("CODETEAM_MANIFEST", "")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")


def checkout(seed, tmp_path, monkeypatch):
    """No mutable files, refs, indexes or tool state shared between examples."""
    isolate(tmp_path, monkeypatch)
    return shutil.copytree(seed, tmp_path / "repo", symlinks=True)


def commit(repo):
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "contract input")
    return git(repo, "rev-parse", "HEAD")
