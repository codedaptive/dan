"""Refused zone moves and resolution of an older conflict through a request folder."""
import importlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]
cl = setup.load_entry("cl_refused_move_real")


@pytest.fixture
def conflicted_zone(tmp_path, monkeypatch):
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
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", "Fixture"),
                 ("config", "user.email", "fixture@local"), ("config", "commit.gpgSign", "false")):
        setup.git(repo, *args)
    (repo / "web").mkdir()
    (repo / "web" / "a.txt").write_text("seed\n")
    for args in (("add", "."), ("commit", "-qm", "seed"), ("branch", "integration"), ("branch", "landing")):
        setup.git(repo, *args)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[land]\nv55 = true\nseed_index = false\n'
                        '[[lanes]]\nname = "web"\npath = "web"\nowns = ["web"]\n')
    team = cl.Team(manifest)
    cfg = cl.jj_config(team)
    cl.ensure_jj_repo(team, cfg)
    zone, _ = cl.ensure_zone_folder(team, "web", cfg)

    def jj(*args, cwd=repo):
        return subprocess.run([JJ, "--no-pager", *args], cwd=cwd, env=dict(os.environ, JJ_CONFIG=str(cfg)),
                              check=True, capture_output=True, text=True).stdout.strip()

    (zone / "web" / "a.txt").write_text("zone work\n")
    jj("describe", "-m", "zone work", cwd=zone)
    jj("bookmark", "set", "zone/web", "-r", "@", cwd=zone)
    jj("new", "main", "-m", "base change")
    (repo / "web" / "a.txt").write_text("base work\n")
    jj("bookmark", "set", "main", "-r", "@")
    jj("rebase", "-s", "zone/web", "-d", "main", cwd=zone)
    conflict = jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone)
    change = jj("log", "--no-graph", "-r", "zone/web", "-T", "change_id", cwd=zone)
    assert jj("log", "--no-graph", "-r", "conflicts() & zone/web", "-T", "commit_id", cwd=zone) == conflict
    jj("new", "zone/web", "-m", "clean tip", cwd=zone)
    (zone / "web" / "tip.txt").write_text("tip work\n")
    jj("bookmark", "set", "zone/web", "-r", "@", cwd=zone)
    jj("new", "main", "-m", "new base")
    (repo / "base.txt").write_text("published\n")
    jj("bookmark", "set", "main", "-r", "@")
    jj("new", "main")
    return team, cfg, zone, jj, conflict, change


def test_refused_move_records_and_notifies_once(conflicted_zone):
    team, cfg, zone, jj, conflict, _ = conflicted_zone
    team.notify = Mock()
    tip = jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone)
    record = team.dir / "v55-moves.json"
    cl.move_zones_onto(team, "main", ["web"], cfg)
    assert jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone) == tip
    assert (json.loads(record.read_text()) if record.exists() else {}) == {"web": "conflicted"}
    team.notify.assert_called_once()
    recipient, kind, message = team.notify.call_args.args
    assert (recipient, kind) == ("Coord-web", "REQUEST")
    assert "zone/web not moved: conflicts to resolve in" in message
    assert conflict[:12] in message
    assert "web/a.txt" in message
    assert "it moves onto main" in message
    cl.move_zones_onto(team, "main", ["web"], cfg)
    assert json.loads(record.read_text()) == {"web": "conflicted"}
    team.notify.assert_called_once()


def test_folder_remove_preserves_resolved_zone_ancestry(conflicted_zone):
    team, cfg, zone, jj, conflict, change = conflicted_zone
    old_tip = jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone)
    tip_change = jj("log", "--no-graph", "-r", "zone/web", "-T", "change_id", cwd=zone)
    cl.cmd_wo_cut(team, SimpleNamespace(zone="web", wo="resolve", paths=None, staff_as_orc=False))
    tree = Path(team.wo("resolve")["tree"])
    jj("new", conflict, cwd=tree)
    (tree / "web" / "a.txt").write_text("resolved work\n")
    jj("squash", cwd=tree)
    resolved_tip = jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=tree)
    assert resolved_tip != old_tip
    cl.cmd_folder_remove(team, SimpleNamespace(wo="resolve", force=False))
    assert not tree.exists()
    assert jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone) == resolved_tip
    assert jj("log", "--no-graph", "-r", "zone/web", "-T", "change_id", cwd=zone) == tip_change
    assert jj("log", "--no-graph", "-r", "zone/web-", "-T", "change_id", cwd=zone) == change
    assert jj("log", "--no-graph", "-r", "conflicts() & ::zone/web", "-T", "commit_id", cwd=zone) == ""
    assert jj("file", "show", "-r", "zone/web-", "web/a.txt", cwd=zone) == "resolved work"
