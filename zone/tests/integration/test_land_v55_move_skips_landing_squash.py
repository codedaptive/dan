"""A landing holds its squash until its zone can safely move."""
import importlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration group only"),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]
cl = setup.load_entry("cl_move_skips_landing_real", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
jj = cl.codeteam_jj


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_")):
            monkeypatch.delenv(key)
    config = tmp_path / "jj.toml"
    monkeypatch.setenv("JJ_CONFIG", str(config))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / jj.CONFIG_HOME))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    monkeypatch.setenv("LC_ALL", "C")
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    repo = tmp_path / "repo"
    remote = tmp_path / "remote.git"

    def run(args, cwd=tmp_path):
        result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        assert result.returncode == 0, f"{args!r}: {result.stdout}\n{result.stderr}"
        return result.stdout.strip()

    def git(*args, cwd=tmp_path):
        return run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false", "-c", f"core.hooksPath={hooks}", *args], cwd)

    def command(*args, cwd=repo):
        return run([jj.JJ, "--no-pager", "--color", "never", "--config", 'ui.editor="false"', *args], cwd)

    git("init", "--bare", "-b", "main", str(remote))
    git("init", "-b", "main", str(repo))
    (repo / "b").mkdir()
    (repo / "b/file").write_text("seed\n")
    (repo / "upstream").write_text("seed\n")
    git("add", ".", cwd=repo)
    git("commit", "-m", "seed", cwd=repo)
    git("remote", "add", "origin", str(remote), cwd=repo)
    git("push", "-u", "origin", "main", cwd=repo)
    jj.write_config(config, user_name="Test", user_email="test@example.invalid", base_bookmark="main")
    jj.setup_repo(repo, config=config, base="main")
    command("bookmark", "create", "zone/b", "-r", "main")
    zone = tmp_path / "zwt/b"
    zone.parent.mkdir()
    jj.add_zone_folder(repo, zone, "zone-b", "zone/b", ["b"], config=config)
    team_dir = tmp_path / "land"
    team_dir.mkdir()
    team = SimpleNamespace(root=tmp_path, dir=team_dir, repo=repo, v55=True, m={"base": "main"}, notify=Mock(), c=lambda key, default: default)
    monkeypatch.setattr(cl, "jj_config", lambda team: config)
    monkeypatch.setattr(cl, "approved_commit", lambda team, zone, commit=None: None)
    monkeypatch.setattr(cl, "widen_zone_folder", Mock())
    return SimpleNamespace(repo=repo, zone=zone, config=config, team=team, git=git, jj=command)


def test_landing_squash_stays_held_until_retry(sandbox):
    box = sandbox
    (box.zone / "b/file").write_text("zone work\n")
    box.jj("describe", "-m", "zone work", cwd=box.zone)
    box.jj("bookmark", "set", "zone/b", "-r", "@", cwd=box.zone)
    made = jj.squash(box.repo, box.zone, "main", "zone/b", "zone squash", config=box.config)
    box.jj("new", "main", made.commit_id, "-m", "landing")
    box.jj("bookmark", "create", "integration", "-r", "@")
    landing = box.team.dir / cl.LANDING_FILE
    landing.write_text(json.dumps({"change_id": made.change_id, "commit": made.commit_id, "zone": "b"}))

    box.jj("new", "main", "-m", "publish upstream")
    (box.repo / "upstream").write_text("published\n")
    box.jj("bookmark", "set", "main", "-r", "@")
    box.jj("new", "main")
    cl.move_zones_onto(box.team, "main", ["b"], box.config)

    path = box.team.dir / cl.MOVES_FILE
    assert (json.loads(path.read_text()) if path.exists() else {}) == {"b": "later"}
    commits = box.jj("log", "--no-graph", "-r", f"change_id({made.change_id})", "-T", 'commit_id ++ "\\n"').splitlines()
    assert commits == [made.commit_id]
    parents = box.jj("log", "--no-graph", "-r", "parents(integration)", "-T", 'commit_id ++ "\\n"').splitlines()
    assert made.commit_id in parents
    ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", "main", "zone/b"], cwd=box.repo, capture_output=True)
    assert ancestor.returncode == 1

    box.jj("bookmark", "set", "main", "-r", "integration", "--allow-backwards")
    landing.unlink()
    cl.retry_zone_moves(box.team)
    assert not path.exists()
    box.git("merge-base", "--is-ancestor", "main", "zone/b", cwd=box.repo)
    commits = box.jj("log", "--no-graph", "-r", f"change_id({made.change_id})", "-T", 'commit_id ++ "\\n"').splitlines()
    assert len(commits) == 1
