"""A landing holds its squash until its zone can safely move."""
import contextlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import threading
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


def test_move_sees_landing_started_after_snapshot(sandbox, monkeypatch):
    box = sandbox
    (box.zone / "b/file").write_text("zone work\n")
    box.jj("describe", "-m", "zone work", cwd=box.zone)
    box.jj("bookmark", "set", "zone/b", "-r", "@", cwd=box.zone)
    made = jj.squash(box.repo, box.zone, "main", "zone/b", "zone squash", config=box.config)
    box.jj("new", "main", "-m", "publish upstream")
    (box.repo / "upstream").write_text("published\n")
    box.jj("bookmark", "set", "main", "-r", "@")
    box.jj("new", "main")
    landing = box.team.dir / cl.LANDING_FILE
    assert not landing.exists()
    save = cl.save_moves_record

    def save_after_landing(*args, **kwargs):
        landing.write_text(json.dumps({"change_id": made.change_id, "commit": made.commit_id, "zone": "b"}))
        return save(*args, **kwargs)

    monkeypatch.setattr(cl, "save_moves_record", save_after_landing)
    cl.move_zones_onto(box.team, "main", ["b"], box.config)
    path = box.team.dir / cl.MOVES_FILE
    assert (json.loads(path.read_text()) if path.exists() else {}) == {"b": "later"}
    commits = box.jj("log", "--no-graph", "-r", f"change_id({made.change_id})", "-T", 'commit_id ++ "\\n"').splitlines()
    assert commits == [made.commit_id]
    ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", "main", "zone/b"], cwd=box.repo, capture_output=True)
    assert ancestor.returncode == 1


def test_move_waits_for_g6_hold_before_merging(sandbox, monkeypatch):
    box = sandbox
    (box.zone / "b/file").write_text("zone work\n")
    box.jj("describe", "-m", "zone work", cwd=box.zone)
    box.jj("bookmark", "set", "zone/b", "-r", "@", cwd=box.zone)
    made = jj.squash(box.repo, box.zone, "main", "zone/b", "zone squash", config=box.config)
    box.jj("bookmark", "create", "integration", "-r", "main")
    box.jj("new", "main", "-m", "publish upstream")
    (box.repo / "upstream").write_text("published\n")
    box.jj("bookmark", "set", "main", "-r", "@")
    box.jj("new", "main")
    box.team.integration = "integration"
    monkeypatch.setattr(cl, "zone_squash", lambda *args: made.change_id)
    monkeypatch.setattr(cl, "check_landing_approval", lambda *args: None)
    monkeypatch.setattr(cl, "integration_folder", lambda *args: box.repo)
    monkeypatch.setattr(cl, "integration_onto_base", lambda *args: None)
    snapshot, proceed, reached = (threading.Event() for _ in range(3))
    move_asks = threading.Event()
    errors = []
    save, file_lock, land = cl.save_moves_record, cl.file_lock, jj.land

    def save_after_snapshot(*args, **kwargs):
        if threading.current_thread() is move_thread and not snapshot.is_set():
            snapshot.set()
            assert proceed.wait(60)
        return save(*args, **kwargs)

    @contextlib.contextmanager
    def observe_lock(path):
        if threading.current_thread() is move_thread and path.name == "v55-hold-b.lock":
            move_asks.set()
            reached.set()
        with file_lock(path):
            yield

    def move():
        try:
            cl.move_zones_onto(box.team, "main", ["b"], box.config)
        except Exception as error:
            errors.append(error)
        finally:
            reached.set()

    def merge(*args, **kwargs):
        proceed.set()
        assert reached.wait(60)
        return land(*args, **kwargs)

    monkeypatch.setattr(cl, "save_moves_record", save_after_snapshot)
    monkeypatch.setattr(cl, "file_lock", observe_lock)
    monkeypatch.setattr(jj, "land", merge)
    move_thread = threading.Thread(target=move)
    move_thread.start()
    try:
        assert snapshot.wait(60)
        assert not (box.team.dir / cl.LANDING_FILE).exists()
        _, commit, result = cl.land_under_zit_lock(box.team, made.change_id, made.change_id, "b", box.config)
    finally:
        proceed.set()
        move_thread.join(60)
    assert not move_thread.is_alive()
    assert not errors
    assert result.landed and commit == made.commit_id
    parents = box.jj("log", "--no-graph", "-r", "parents(integration)", "-T", 'commit_id ++ "\\n"').splitlines()
    assert made.commit_id in parents
    commits = box.jj("log", "--no-graph", "-r", f"change_id({made.change_id})", "-T", 'commit_id ++ "\\n"').splitlines()
    assert commits == [made.commit_id]
    path = box.team.dir / cl.MOVES_FILE
    assert (json.loads(path.read_text()) if path.exists() else {}) == {"b": "later"}
    assert move_asks.is_set()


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
