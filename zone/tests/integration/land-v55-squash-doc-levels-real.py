"""Doc-Level carry through the real landing command and history backends."""
import importlib
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

setup = importlib.import_module("land-v55-setup")
_REAL = Path(__file__).resolve().parents[3] / "zone/tests/integration/test_codeteam_jj_real.py"
_SPEC = importlib.util.spec_from_file_location("codeteam_jj_real_helpers", _REAL)
_real = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_real)
sandbox = _real.sandbox


@pytest.mark.parametrize("history", [pytest.param("mr", id="mr-first-squash")])
def test_squash_carries_mr_member_level(tmp_path, monkeypatch, history):
    cl = setup.land_module(monkeypatch, tmp_path, "land_squash_mr_real")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg-state"))
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        f'[land]\nv55 = true\nhistory = "{history}"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    subprocess.run(["git", "init", "--bare", str(tmp_path / "origin.git")], check=True, capture_output=True)
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid")):
        setup.git(repo, *args)
    (repo / "a").mkdir()
    (repo / "a/file").write_text("base\n")
    for args in (("add", "-A"), ("commit", "-m", "base"),
                 ("remote", "add", "origin", str(tmp_path / "origin.git")), ("push", "origin", "main"),
                 ("branch", "integration"), ("branch", "zone/a")):
        setup.git(repo, *args)
    cfg = tmp_path / "settings.toml"
    cfg.write_text("")
    cl.codeteam_jj.setup_repo(repo, config=cfg, base="main", integration="integration", zones={"a": ["a"]})
    setup.git(repo, "checkout", "-q", "zone/a")
    (repo / "a/file").write_text("work\n")
    setup.git(repo, "commit", "-qam", "work\n\nDoc-Level: docs/A.md major")
    setup.git(repo, "checkout", "-q", "main")
    team = cl.Team(manifest)
    (team.root / "zwt/a").mkdir(parents=True)

    cl.cmd_squash(team, SimpleNamespace(zone="a", message="m"))

    message = setup.git(repo, "for-each-ref", "--format=%(contents)", "refs/mortar/squash/a").stdout
    assert "Doc-Level: docs/A.md major" in message.splitlines()


@pytest.mark.parametrize("rework", [pytest.param(False, id="jj-first-squash"), pytest.param(True, id="jj-rework")])
def test_squash_carries_jj_member_level(sandbox, tmp_path, monkeypatch, rework):
    box = sandbox
    cl = setup.land_module(monkeypatch, tmp_path, "land_squash_jj_real")
    monkeypatch.setenv("JJ_CONFIG", str(box.config))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(box.config.parent / _real.jj_folders.CONFIG_HOME))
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
    _real.jj_folders.add_zone_folder(box.repo, zone, "zone-a", "zone/a", ["zone"], config=box.config)
    (zone / "zone/src/widget.py").write_text("first work\n")
    _real._record(box, zone, "zone/a", "work" if rework else "work\n\nDoc-Level: docs/A.md major")
    cl.cmd_squash(team, SimpleNamespace(zone="a", message="m"))
    if rework:
        (zone / "zone/deps/helper.py").write_text("more work\n")
        _real._record(box, zone, "zone/a", "more\n\nDoc-Level: docs/A.md major")
        cl.cmd_squash(team, SimpleNamespace(zone="a", message=None))

    message = box.jj("log", "--no-graph", "-r", "zone/a", "-T", "description", cwd=zone)
    assert "Doc-Level: docs/A.md major" in message.splitlines()
