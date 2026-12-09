"""Idle cleanup leaves a retired request's record alone."""
import importlib
import json
import os
import subprocess
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_clean_idle_jj_real")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="zone integration only")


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
