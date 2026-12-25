# codechi:test zit
import json
import os
import subprocess
from pathlib import Path

import pytest

from dan.landing.checks.context import tool_check_base
from dan.program.landing import open_landing


@pytest.mark.parametrize("zone_index,record_index,expected_index", [
    pytest.param(0, 1, 1, id="record-base-newer"),
    pytest.param(1, 0, 1, id="zone-base-newer"),
    pytest.param(1, 1, 1, id="equal"),
])
def test_tool_check_base(tmp_path, monkeypatch, zone_index, record_index, expected_index):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", "CCDAN_")):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    commits = []
    for message in ("older", "newer"):
        git(repo, "commit", "--allow-empty", "-m", message)
        commits.append(git(repo, "rev-parse", "HEAD"))
    git(repo, "update-ref", "refs/heads/zone/app", commits[zone_index])
    top = tmp_path / "request"
    git(repo, "worktree", "add", "-b", "request", str(top))
    git(top, "commit", "--allow-empty", "-m", "request work")
    git_dir = Path(git(top, "rev-parse", "--absolute-git-dir"))
    (git_dir / "wuji-folder.json").write_text(json.dumps({
        "kind": "request", "zone": "app", "base": commits[record_index],
    }))
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f"repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path))}\n"
        'base = "main"\n[land]\nenabled = true\nv55 = true\n'
        '[[lanes]]\nname = "app"\npath = "app"\n'
    )
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    team.save_wo({"wo": "R", "tree": str(top), "zone": "app", "partners": []})
    assert ports.request_partners(team, "app", "R") == []
    result = tool_check_base(ports, team, top)
    assert result == commits[expected_index]
    assert result == ports.zone_ports().request_base(top)
