"""Idle cleanup recognizes real jj request and zone folders and cleans their build output only when idle."""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_clean_idle_jj_real")
JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / "config"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@local")
    git("config", "commit.gpgSign", "false")
    (repo / "app").mkdir()
    (repo / "app" / "file.txt").write_text("seed\n")
    (repo / "lib").mkdir()
    (repo / "lib" / "l.txt").write_text("seed\n")
    git("add", ".")
    git("commit", "-qm", "seed")
    git("branch", "integration")
    git("branch", "landing")
    return tmp_path, repo


@pytest.mark.parametrize("idle_hours, cleaned, no_git, zone_folder, build_folder", [
    (None, False, False, False, "cargo-target"), (0, True, False, False, "cargo-target"),
    (None, False, True, False, "cargo-target"), (0, True, True, False, "cargo-target"),
    (0, True, False, True, "cargo-target"),
    (0, True, False, False, "target"), (0, True, False, False, ".build"),
    (0, True, False, False, "DerivedData"), (0, False, False, False, "node_modules"),
], ids=["fresh", "idle", "no-git", "no-git-idle", "idle-zone-folder", "target", "build", "derived-data",
        "node-modules"])
def test_clean_idle_jj_request_folder(sandbox, idle_hours, cleaned, no_git, zone_folder, build_folder):
    root, repo = sandbox
    manifest = root / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root / "team"))}\n'
                        '[land]\nv55 = true\nseed_index = false\n'
                        + (f'idle_hours = {idle_hours}\n' if idle_hours is not None else '')
                        + '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "lib"\npath = "lib"\n')
    team = cl.Team(manifest)
    cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="request", paths=None, staff_as_orc=False))
    rec = team.wo("request")
    folder = Path(rec["tree"])
    assert rec["workspace"]
    assert (folder / ".jj").is_dir()
    assert not (folder / "lib" / "l.txt").exists()
    if no_git:
        (folder / ".git").unlink()
        git = subprocess.run(["git", "log", "-1"], cwd=folder, capture_output=True, text=True)
        assert git.returncode != 0
        jj = subprocess.run([JJ, "--ignore-working-copy", "log", "--no-graph", "-r", "@", "-T", "commit_id"],
                            cwd=folder, env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))),
                            capture_output=True, text=True)
        assert jj.returncode == 0, jj.stderr
    target = (Path(rec["zone_folder"]) if zone_folder else folder) / build_folder
    target.mkdir()
    notifications = []
    team.notify = lambda *args, **kwargs: notifications.append((args, kwargs))

    cl.clean_idle(team)

    rec = team.wo("request")
    assert notifications == []
    assert "not_a_git_tree" not in rec
    if not zone_folder:
        assert ("cleaned" in rec) is cleaned
    assert target.exists() is not cleaned


def test_clean_idle_ignores_retired_request(sandbox):
    root, repo = sandbox
    manifest = root / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root / "team"))}\n'
                        '[land]\nv55 = true\n[[lanes]]\nname = "app"\npath = "app"\n')
    team = cl.Team(manifest)
    tree = root / "retired"
    (tree / ".codegraph").mkdir(parents=True)
    record = {"wo": "request", "tree": str(tree), "retired": "joined"}
    retired = team.dir / "wo" / "request.retired.json"
    retired.write_text(json.dumps(record))
    notifications = []
    team.notify = lambda *args, **kwargs: notifications.append((args, kwargs))

    cl.clean_idle(team)

    assert notifications == []
    assert not team.wo_file("request").exists()
    assert json.loads(retired.read_text()) == record


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
