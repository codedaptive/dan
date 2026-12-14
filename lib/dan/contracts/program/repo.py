"""Temporary Git repositories for the two CLI contracts."""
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


def repository(tmp_path, monkeypatch):
    executable("git")
    for name in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_COMMON_DIR", "ZONE_CCJIN"):
        monkeypatch.delenv(name, raising=False)
    for name in ("HOME", "XDG_STATE_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        monkeypatch.setenv(name, str(tmp_path / name))
    (tmp_path / "HOME").mkdir()
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("CCJIN_MOOT", "0")
    monkeypatch.setenv("CODETEAM_MANIFEST", "")
    repo = tmp_path / "repo"
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    git(repo, "config", "user.name", "Dan contract")
    git(repo, "config", "user.email", "contract@example.invalid")
    return repo


def commit(repo):
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "contract input")
    return git(repo, "rev-parse", "HEAD")
