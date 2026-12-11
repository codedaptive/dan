import os
import shutil
import subprocess
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(
    "case",
    ["reachable-authenticated", "no-origin", "unreachable", "not-authenticated"],
)
def test_repo_access_missing(case, tmp_path, monkeypatch, load_session_module):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "repo"
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True, text=True)
    if case != "unreachable":
        subprocess.run(["git", "init", "--bare", str(origin)], check=True, capture_output=True, text=True)
    if case != "no-origin":
        subprocess.run(
            ["git", "-C", str(repo), "remote", "add", "origin", str(origin)],
            check=True, capture_output=True, text=True,
        )
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\nexit " + ("1" if case == "not-authenticated" else "0") + "\n")
    gh.chmod(0o755)
    monkeypatch.setenv("CODETEAM_GH", str(gh))
    team = SimpleNamespace(repo=repo, repo_name="example")
    host = SimpleNamespace(os=os, subprocess=subprocess, shutil=shutil)
    module = load_session_module("init/repo_access_missing", host)
    result = module.repo_access_missing(team)

    if case == "no-origin":
        assert result == (
            f"step 2, repo: {repo} has no origin; gh repo create codedaptive/example --private, then "
            f"git -C {repo} remote add origin https://github.com/codedaptive/example.git"
        )
    elif case == "unreachable":
        assert result.startswith(f"step 2, repo: origin {origin} is not reachable (")
        assert result.endswith("); fix the remote or run gh auth login")
    elif case == "not-authenticated":
        assert result == "step 2, repo: gh is not authenticated; run gh auth login"
    else:
        assert result is None


