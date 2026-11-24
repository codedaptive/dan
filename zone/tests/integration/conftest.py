"""Puts the repo's share/ on sys.path once, so the pytest files here import share modules by name, and gives the
shared lane's tests two fixtures: `finished`, a finished-process result builder, and `mr_sandbox`, an isolated team
under history "mr" with a builder for its git repository.

No fixture here is autouse and there are no hooks: this folder also holds other lanes' tests. The hyphenated scripts
here run as `python3 FILE`, never load this file, and set up their own imports.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

SHARE = str(Path(__file__).resolve().parents[3] / "share")
if SHARE not in sys.path:
    sys.path.insert(0, SHARE)


@pytest.fixture
def finished():
    """Returns a function that builds a finished-process result (returncode 0, empty stdout and stderr by default)."""
    def build(returncode=0, stdout="", stderr=""):
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)
    return build


@pytest.fixture
def mr_sandbox(tmp_path, monkeypatch):
    """Return (config, command, mr, make_repo) for a team under history "mr" whose XDG and git settings stay under
    tmp_path. command(cwd, *args) runs a program and returns its stripped stdout; mr(cwd, *args) runs
    `~/.local/bin/mr ... --json` and returns its parsed answer. make_repo(user, zones, branches, content=None,
    remote=None) makes tmp_path/repo on main with one commit holding <zone>/file for each zone (its text `content`,
    or the zone's name when None), pushed to a bare tmp_path/<remote> named origin when remote is given, and the
    branches cut from it; it returns the repo's path."""
    for name in ("CONFIG", "STATE", "CACHE"):
        monkeypatch.setenv(f"XDG_{name}_HOME", str(tmp_path / name.lower()))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "mr"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\n')

    def command(cwd, *args):
        return subprocess.run(args, cwd=cwd, check=True, text=True, capture_output=True).stdout.strip()

    def mr(cwd, *args):
        return json.loads(command(cwd, str(Path.home() / ".local/bin/mr"), *args, "--json"))

    def make_repo(user, zones, branches, content=None, remote=None):
        repo = tmp_path / "repo"
        if remote:
            command(tmp_path, "git", "init", "--bare", str(tmp_path / remote))
        command(tmp_path, "git", "init", "-b", "main", str(repo))
        command(repo, "git", "config", "user.name", user)
        command(repo, "git", "config", "user.email", "test@example.invalid")
        for zone in zones:
            (repo / zone).mkdir()
            (repo / zone / "file").write_text(zone if content is None else content)
        command(repo, "git", "add", ".")
        command(repo, "git", "commit", "-m", "base")
        if remote:
            command(repo, "git", "remote", "add", "origin", str(tmp_path / remote))
            command(repo, "git", "push", "origin", "main")
        for branch in branches:
            command(repo, "git", "branch", branch)
        return repo

    return config, command, mr, make_repo
