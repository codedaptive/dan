"""Reworking a squash moves idle request folders without losing their work."""
import importlib
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]
setup = importlib.import_module("land-v55-setup")


@pytest.mark.parametrize("scenario", [
    pytest.param("empty", id="empty-on-squash"),
    pytest.param("edits", id="own-commit-and-unsaved-edit"),
    pytest.param("joined", id="cut-from-joined-work"),
])
def test_rework_moves_idle_request_folder(real_jj_sandbox, real_jj_tools, tmp_path, monkeypatch, capsys, scenario):
    box = real_jj_sandbox
    jj, record = real_jj_tools
    cl = setup.land_module(monkeypatch, tmp_path, "land_squash_moves_folders")
    monkeypatch.setenv("JJ_CONFIG", str(box.config))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(box.config.parent / jj.CONFIG_HOME))
    manifest = box.root / "team.toml"
    manifest.write_text(f'repo = "{box.repo}"\nworktree_root = "{box.root / "team"}"\n'
                        '[land]\nv55 = true\nhistory = "jj"\n'
                        '[[lanes]]\nname = "a"\npath = "zone"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    box.initialize()
    box.jj("bookmark", "create", "zone/a", "-r", "main")
    team = cl.Team(manifest)
    zone = team.root / "zwt/a"
    zone.parent.mkdir(parents=True)
    jj.add_zone_folder(box.repo, zone, "zone-a", "zone/a", ["zone"], config=box.config)
    (zone / "zone/src/widget.py").write_text("first squash\n")
    record(box, zone, "zone/a", "first work")
    cl.cmd_squash(team, SimpleNamespace(zone="a", message="first squash"))
    capsys.readouterr()
    squash_change = box.jj("log", "--no-graph", "-r", "zone/a", "-T", "change_id", cwd=zone)
    squash_commit = box.commit_id("zone/a", cwd=zone)

    request = team.root / "wo/a/wo-1"
    request.parent.mkdir(parents=True)
    worker = team.root / "wo/a/joined"
    if scenario != "joined":
        jj.add_request_folder(box.repo, zone, request, "rwt-wo-1", "zone/a", ["zone"], config=box.config)
    jj.add_request_folder(box.repo, zone, worker, "rwt-joined", "zone/a", ["zone"], config=box.config)
    (worker / "zone/deps/helper.py").write_text("joined work\n")
    record(box, worker, "joined-tip", "joined work")
    assert jj.join(box.repo, worker, "joined-tip", "zone/a", config=box.config).status == "joined"
    jj.remove_folder(zone, "rwt-joined", config=box.config)
    if scenario == "joined":
        jj.add_request_folder(box.repo, zone, request, "rwt-wo-1", "zone/a", ["zone"], config=box.config)
    team.save_wo({"wo": "wo-1", "zone": "a", "tree": str(request), "workspace": "rwt-wo-1"})
    ledger = team.root / "workcrews/a/.ledger.md"
    ledger.parent.mkdir(parents=True)
    ledger.write_text(f"wo-1 · handed back · {request}\n")
    own_change = None
    if scenario == "edits":
        (request / "zone/src/own.py").write_text("own committed work\n")
        box.jj("describe", "-m", "own work", cwd=request)
        own_change = box.jj("log", "--no-graph", "-r", "@", "-T", "change_id", cwd=request)
        box.jj("new", cwd=request)
        (request / "zone/src/unsaved.py").write_text("unsaved edit\n")

    try:
        cl.cmd_squash(team, SimpleNamespace(zone="a", message=None))
    except SystemExit as exc:
        code = exc.code
    else:
        code = 0
    out = capsys.readouterr()
    assert code == 0, out.err
    new_commit = box.commit_id("zone/a", cwd=zone)
    assert out.out.split() == ["rework", squash_change, new_commit]
    assert "rwt-wo-1" in out.err
    assert new_commit != squash_commit
    assert box.jj("log", "--no-graph", "-r", "zone/a", "-T", "change_id", cwd=zone) == squash_change
    assert box.commit_id(f"{new_commit} & ::@", cwd=request) == new_commit
    assert box.jj("file", "show", "-r", "zone/a", "zone/deps/helper.py", cwd=zone) == "joined work"
    if own_change:
        assert box.jj("log", "--no-graph", "-r", f"{own_change} & ::@", "-T", "change_id", cwd=request) == own_change
        assert box.jj("file", "show", "-r", own_change, "zone/src/own.py", cwd=request) == "own committed work"
        assert (request / "zone/src/unsaved.py").read_text() == "unsaved edit\n"
        assert box.jj("file", "show", "-r", "@", "zone/src/unsaved.py", cwd=request) == "unsaved edit"
