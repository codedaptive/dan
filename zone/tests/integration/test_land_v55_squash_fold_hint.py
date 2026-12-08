"""Squash refusals for clean and conflicted tips over older conflicts; a refused rework leaves a request folder in place."""
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]
cl = setup.load_entry("cl_squash_fold_hint")


@pytest.mark.parametrize("case", ["clean-tip", "conflicted-tip", "marker-only", "conflicted-rework"])
def test_squash_refuses_conflicted_ancestry(tmp_path, monkeypatch, capsys, case):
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
    recorded = None
    if case == "conflicted-rework":
        cl.cmd_squash(team, SimpleNamespace(zone="web", message=None, fixes=[]))
        recorded = cl.codeteam_jj.squash_recorded(team.repo, "zone/web")
        assert recorded is not None
        request = team.root / "wo/web/wo-1"
        request.parent.mkdir(parents=True)
        cl.codeteam_jj.add_request_folder(team.repo, zone, request, "rwt-wo-1", "zone/web", ["web"], config=cfg)
        team.save_wo({"wo": "wo-1", "zone": "web", "tree": str(request), "workspace": "rwt-wo-1"})
        ledger = team.root / "workcrews/web/.ledger.md"
        ledger.parent.mkdir(parents=True)
        ledger.write_text(f"wo-1 · handed back · {request}\n")
        request_wc = jj("log", "--no-graph", "-r", "@", "-T", 'change_id ++ " " ++ commit_id', cwd=request)
        jj("new", "main", "-m", "new work", cwd=zone)
        (zone / "web" / "a.txt").write_text("new zone work\n")
        jj("bookmark", "set", "zone/web", "-r", "@", "--allow-backwards", cwd=zone)
        jj("rebase", "-s", "zone/web", "-d", recorded, cwd=zone)
        conflict = jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone)
        assert jj("log", "--no-graph", "-r", "conflicts() & zone/web", "-T", "commit_id", cwd=zone) == conflict
    if case == "marker-only":
        marker = zone / "web" / ".jjconflict-base-0" / "a.txt"
        marker.parent.mkdir()
        marker.write_text("unresolved\n")
    elif case != "conflicted-rework":
        jj("new", "main", "-m", "base change")
        (repo / "web" / "a.txt").write_text("base work\n")
        jj("bookmark", "set", "main", "-r", "@")
        jj("rebase", "-s", "zone/web", "-d", "main", cwd=zone)
        conflict = jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone)
        assert jj("log", "--no-graph", "-r", "conflicts() & zone/web", "-T", "commit_id", cwd=zone) == conflict
        jj("new", "zone/web", "-m", "tip", cwd=zone)
        if case == "clean-tip":
            (zone / "web" / "a.txt").write_text("resolved work\n")
        else:
            (zone / "web" / "tip.txt").write_text("tip work\n")
        jj("bookmark", "set", "zone/web", "-r", "@", cwd=zone)
    tip = jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone)
    if case == "conflicted-tip":
        assert tip in jj("log", "--no-graph", "-r", "conflicts() & zone/web", "-T", "commit_id", cwd=zone)
    changes = jj("log", "--no-graph", "-r", "main..zone/web", "-T", 'change_id ++ "\\n"', cwd=zone)
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        cl.cmd_squash(team, SimpleNamespace(zone="web", message=None, fixes=[]))
    assert exc.value.code == 2
    out, err = capsys.readouterr()
    assert jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone) == tip
    assert jj("log", "--no-graph", "-r", "main..zone/web", "-T", 'change_id ++ "\\n"', cwd=zone) == changes
    assert cl.codeteam_jj.squash_recorded(team.repo, "zone/web") == recorded
    if case == "conflicted-rework":
        assert request.is_dir()
        assert jj("log", "--no-graph", "-r", "@", "-T", 'change_id ++ " " ++ commit_id', cwd=request) == request_wc
    assert not any(re.fullmatch(r"squash \S+ \S+ conflicted", line) for line in out.splitlines())
    if case == "marker-only":
        assert "web/.jjconflict-base-0/a.txt" in err
    elif case == "clean-tip":
        assert (f"zone/web's tip {tip} is clean and only older commits are conflicted: "
                f"fold {conflict}::{tip}- into it with codeteam-land <manifest> fold web") in err
    else:
        assert tip in err
        assert "web/a.txt" in err
    assert "jj squash" not in err
