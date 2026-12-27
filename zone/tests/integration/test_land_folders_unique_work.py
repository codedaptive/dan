# codechi:test zit
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from dan.landing.folders.unique_work import keep_unique_work
from dan.landing.shared.records import team_type
from dan.model.errors import GitError
from dan.program.landing import landing_ports


@pytest.mark.parametrize("case", ["gone", "nested", "both-gone-joined", "both-gone-unjoined"])
def test_keep_unique_work(tmp_path, monkeypatch, case):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", "CCDAN_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.invalid")

    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), *map(str, args)], text=True,
                              capture_output=True, check=True).stdout.strip()

    git("init", "-b", "main")
    (repo / "file").write_text("base\n")
    git("add", "file")
    git("commit", "-m", "base")
    remote = tmp_path / "remote.git"
    git("init", "--bare", remote)
    git("push", remote, "HEAD:refs/heads/zone/2.x/app")
    workspace = "work"
    if case in ("gone", "nested"):
        git("switch", "-c", f"req/app/{workspace}")
        (repo / "file").write_text("unique\n")
        git("commit", "-am", "unique")
        tip = git("rev-parse", f"refs/heads/req/app/{workspace}")
        git("switch", "main")
    tree = repo / "nested" if case == "nested" else tmp_path / "gone"
    if case == "nested":
        tree.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path))}\n'
                        f'[land]\nenabled = true\nzone_remote = {json.dumps(str(remote))}\n')
    ports = landing_ports(Path(__file__).resolve().parents[3] / "bin")
    team = team_type(ports)(manifest, create=False)
    prefix = "refs/heads/checkpoint/2.x/app/"
    if case == "both-gone-joined":
        with pytest.raises(GitError):
            keep_unique_work(ports, team, {"zone": "app", "workspace": workspace}, tree, joined=True)
        return
    result = keep_unique_work(ports, team, {"zone": "app", "workspace": workspace}, tree,
                              joined=case != "both-gone-unjoined")
    if case == "both-gone-unjoined":
        assert result is None
        assert git("--git-dir", remote, "for-each-ref", "--format=%(refname)", prefix) == ""
    else:
        ref, sha = result
        assert ref.startswith(prefix) and sha == tip
        assert re.fullmatch(re.escape(prefix) + r"\d{8}T\d{6}Z-" + tip[:12], ref)
        assert git("--git-dir", remote, "rev-parse", ref) == tip
