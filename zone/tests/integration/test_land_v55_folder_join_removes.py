"""Successful joins remove request folders before zone integration runs."""
import importlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]
cl = setup.load_entry("cl_folder_join_removes")


@pytest.mark.parametrize("case", ["join-removes", "g4-fail-cuts-new-folder"])
def test_join_removes_request_folder(tmp_path, monkeypatch, capsys, case):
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
    (repo / "app").mkdir()
    (repo / "app" / "a.txt").write_text("seed\n")
    for args in (("add", "."), ("commit", "-qm", "seed"), ("branch", "integration"), ("branch", "landing")):
        setup.git(repo, *args)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[land]\nv55 = true\nseed_index = false\n'
                        '[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\n')
    team = cl.Team(manifest)
    args = SimpleNamespace(zone="app", wo="w", paths=None, staff_as_orc=False)
    assert cl.cmd_wo_cut(team, args) in (None, 0)
    rec = team.wo("w")
    tree = Path(rec["tree"])
    (tree / "app" / "a.txt").write_text("joined change\n")
    subprocess.run([JJ, "commit", "-m", "request change"], cwd=tree,
                   env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))), check=True, capture_output=True, text=True)
    output = tree / "cargo-target" / "debug" / "build-output"
    output.parent.mkdir(parents=True)
    output.write_text("build\n")
    capsys.readouterr()
    assert cl.cmd_join(team, SimpleNamespace(wo="w")) in (None, 0)
    assert capsys.readouterr() == ("joined w: zone/app\n", "")
    if case == "g4-fail-cuts-new-folder":
        monkeypatch.setattr(cl, "zit_passes", lambda *args: False)
        with pytest.raises(SystemExit) as failure:
            cl.cmd_zit(team, SimpleNamespace(zone="app"))
        assert failure.value.code == 3
        assert "zit app: FAIL" in capsys.readouterr().out.splitlines()
        expected_base = setup.git(repo, "rev-parse", "zone/app").stdout.strip()
        try:
            cut_result = cl.cmd_wo_cut(team, args)
        except SystemExit as exc:
            cut_result = exc.code
        assert cut_result in (None, 0)
        assert tree.is_dir()
        assert team.wo("w")["base"] == expected_base
        return
    assert not tree.exists()
    assert not output.exists()
    assert not team.wo_file("w").exists()
    retired = json.loads((team.dir / "wo" / "w.retired.json").read_text())
    assert retired["joined"]
    assert retired["removed_by"] == "join"
