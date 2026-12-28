# codechi:test zit
import json
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders import join, setup, zones
from dan.landing.land_files import SETS_FILE
from dan.landing.wo_trees.cut import cmd_wo_cut
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing


@pytest.mark.parametrize(
    "ahead,in_set,advised",
    [(False, False, False), (True, False, True), (True, True, False)],
    ids=["on-base", "not-on-base", "in-set"],
)
def test_wo_cut_partner_advisory_and_join(tmp_path, monkeypatch, capsys, ahead, in_set, advised):
    binary = shutil.which(ccwuji_binary(os.path.expanduser, os.path.exists))
    if binary is None:
        pytest.fail("ccwuji is unavailable at the path used by the Wuji port")
    home = tmp_path / "home"
    local_bin = home / ".local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "ccwuji").symlink_to(binary)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_SSH_COMMAND", "ssh")

    repo = tmp_path / "repo"
    for zone in ("app", "web"):
        (repo / zone).mkdir(parents=True)
        (repo / zone / "file").write_text("base\n")
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."),
                 ("commit", "-m", "base"), ("branch", "integration")):
        subprocess.run(["git", *args], cwd=repo, check=True)
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", str(origin)], cwd=tmp_path, check=True)
    subprocess.run(["git", "remote", "add", "origin", str(origin)], cwd=repo, check=True)
    subprocess.run(["git", "push", "origin", "main", "integration"], cwd=repo, check=True)

    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    setup.ensure_ccwuji_repo(ports, team)
    web = zones.existing_zone_folder(ports, team, "zit", "web")
    if ahead:
        (web / "web/file").write_text("partner\n")
        subprocess.run(["git", "add", "web/file"], cwd=web, check=True)
        subprocess.run(["git", "commit", "-m", "partner"], cwd=web, check=True)
    tip = subprocess.check_output(["git", "rev-parse", "zone/web"], cwd=repo, text=True).strip()
    ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", "zone/web", "main"], cwd=repo)
    assert ancestor.returncode == (1 if ahead else 0)
    capsys.readouterr()

    wo = "dep-advisory"
    if in_set:
        (team.dir / SETS_FILE).write_text(json.dumps({
            "pair": {"members": [{"zone": "app", "wo": wo}, {"zone": "web", "wo": "web-order"}],
                     "named": "now", "squashed": {}, "g4": {}}
        }))
    cmd_wo_cut(ports, team, SimpleNamespace(zone="app", wo=wo, goal="goal", done="done", with_=["web"], paths=None))
    captured = capsys.readouterr()
    folder = tmp_path / "wo" / "app" / wo
    assert captured.out == f"{folder}\n"
    assert folder.is_dir()
    record = team.wo(wo)
    if not advised:
        assert captured.err == ""
        assert "partner_advisories" not in record
        return

    lines = captured.err.splitlines()
    assert len(lines) == 1
    prefix = f"wo-cut {wo}: "
    assert lines[0].startswith(prefix)
    for token in (f"partner web at {tip} ", "land web's zone first", f"set NAME app:{wo}", "SPEC v5.5 §17"):
        assert token in lines[0]
    advisory = lines[0][len(prefix):]
    assert record["partner_advisories"] == [advisory]
    try:
        join.cmd_join(ports, team, SimpleNamespace(wo=wo))
    except SystemExit:
        pass
    assert capsys.readouterr().err.splitlines()[0] == f"join {wo}: {advisory}"
