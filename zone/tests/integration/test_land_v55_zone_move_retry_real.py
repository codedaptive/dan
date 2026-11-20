"""A deferred real zone move survives divergence and can be retried."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration group only"),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]
loader = importlib.machinery.SourceFileLoader("cl_zone_retry_real", str(ROOT / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)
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
        result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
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
    monkeypatch.setattr(cl, "approved_commit", lambda team, change: None)
    return SimpleNamespace(repo=repo, zone=zone, config=config, team=team, git=git, jj=command)


def test_deferred_move_survives_divergence_then_moves_after_repair(sandbox):
    box = sandbox
    (box.zone / "b/file").write_text("zone work\n")
    box.jj("describe", "-m", "zone work", cwd=box.zone)
    box.jj("bookmark", "set", "zone/b", "-r", "@", cwd=box.zone)
    made = jj.squash(box.repo, box.zone, "main", "zone/b", "zone squash", config=box.config)
    request = box.team.root / "request"
    jj.add_request_folder(box.repo, box.zone, request, "request-b", "zone/b", ["b"], config=box.config)
    box.jj("new", "main", "-m", "publish upstream")
    (box.repo / "upstream").write_text("published\n")
    box.jj("bookmark", "set", "main", "-r", "@")
    box.jj("new", "main")
    cl.move_zones_onto(box.team, "main", ["b"], box.config)
    path = box.team.dir / "v55-moves.json"
    assert json.loads(path.read_text()) == {"b": "requests"}

    box.jj("describe", "-r", made.change_id, "-m", "rewritten squash", cwd=box.zone)
    box.git("push", "origin", f"{made.commit_id}:refs/heads/zone/b", cwd=box.repo)
    box.jj("git", "fetch")
    commits = box.jj("log", "--no-graph", "-r", f"change_id({made.change_id})", "-T", 'commit_id ++ "\\n"', cwd=box.zone).splitlines()
    assert len(commits) == 2
    cl.retry_zone_moves(box.team)
    assert path.is_file(), "divergent zone must remain listed for retry"
    recorded = json.loads(path.read_text())
    assert recorded["b"].startswith("failed: ")
    assert made.change_id in recorded["b"]

    box.git("push", "origin", "--delete", "zone/b", cwd=box.repo)
    box.jj("git", "fetch")
    box.jj("abandon", made.commit_id, cwd=box.zone)
    jj.remove_folder(box.repo, "request-b", config=box.config)
    cl.retry_zone_moves(box.team)
    box.git("merge-base", "--is-ancestor", "main", "zone/b", cwd=box.repo)
    assert not path.exists()
