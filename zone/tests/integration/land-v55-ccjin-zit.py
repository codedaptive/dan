import importlib
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_lane_jin_toml")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("present,expected", [(False, 127), (True, 0)], ids=["narrow", "complete"])
def test_ccjin_zit(tmp_path, monkeypatch, capsys, present, expected):
    repo, folder = tmp_path / "repo", tmp_path / "folder"
    (repo / "pkg").mkdir(parents=True)
    (folder / "pkg").mkdir(parents=True)
    for path in (repo / "jin.toml", repo / "pkg/jin.toml", folder / "jin.toml"):
        path.touch()
    if present:
        (folder / "pkg/jin.toml").write_text('[[check]]\nid = "pkg-zone"\nlevel = "zone"\n')
    (tmp_path / "ccjin").touch(mode=0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    (tmp_path / "team.toml").write_text(
        f'repo = "{repo}"\nworktree_root = "{tmp_path / "work"}"\n'
        '[[lanes]]\nname = "land"\npath = "pkg"\n[land]\nroot_files = ["jin.toml"]\n')
    team = cl.Team(str(tmp_path / "team.toml"), create=True)

    def run(command, *args, **kwargs):
        output = '{"checks": [{"id": "t"}]}' if present else '{"checks": []}'
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    with patch.object(subprocess, "run", side_effect=run) as calls:
        result = cl.ccjin_zit(team, folder, "land")
    assert result == expected
    commands = [call.args[0][1] for call in calls.call_args_list if Path(call.args[0][0]).name == "ccjin"]
    if present:
        assert commands == ["status", "run"]
    else:
        assert commands == []
        output = capsys.readouterr().out
        assert "could not start" in output and str(folder) in output and "pkg/jin.toml" in output


@pytest.mark.parametrize("fresh,first_exit,expected", [
    pytest.param(False, 1, 0, id="failed-receipt"),
    pytest.param(True, 0, 1, id="flag"),
])
def test_ccjin_zit_fresh_receipts(tmp_path, monkeypatch, fresh, first_exit, expected):
    folder, marker = tmp_path / "repo", tmp_path / "marker"
    folder.mkdir()
    (folder / "input.txt").write_text("input\n")
    (folder / "jin.toml").write_text(
        '[[check]]\nid = "pkg-zone"\nkind = "command"\nlevel = "zone"\n'
        'covers = ["input.txt"]\nrun = ["sh", "-c", \'test -f "$SCRATCH_MARKER"\']\n')
    (tmp_path / "team.toml").write_text(
        f'repo = {json.dumps(str(folder))}\nworktree_root = {json.dumps(str(tmp_path / "work"))}\n'
        '[[lanes]]\nname = "land"\njin_checks = { zone = ["pkg-zone"] }\n'
        f'[env]\nSCRATCH_MARKER = {json.dumps(str(marker))}\nTMPDIR = {json.dumps(str(tmp_path))}\n'
        '[land]\nroot_files = ["jin.toml"]\n')
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("CODETEAM_SESSION", "")
    for args in (["init", "-q"], ["add", "."],
                 ["-c", "user.name=Scratch", "-c", "user.email=scratch@example.invalid",
                  "-c", "core.hooksPath=/dev/null", "commit", "-qm", "base"]):
        subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True)
    team = cl.Team(str(tmp_path / "team.toml"), create=True)
    if fresh:
        marker.touch()
    first = subprocess.run([cl.find_tool("ccjin")[0], "run", "pkg-zone"], cwd=folder,
                           env=cl.team_env(team, "integration"), capture_output=True, text=True)
    assert first.returncode == first_exit, first.stdout + first.stderr
    if fresh:
        marker.unlink()
    else:
        marker.touch()
    assert cl.ccjin_zit(team, folder, "land", *([True] if fresh else [])) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
