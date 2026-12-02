import importlib
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_lane_jin_toml")


@pytest.mark.parametrize("path,ccjin,expected", [
    ("app", True, ["app/jin.toml"]),
    ("app/sub/", True, ["app/sub/jin.toml"]),
    (".", True, []),
    (None, True, []),
    ("app", False, []),
])
def test_lane_jin_toml(path, ccjin, expected):
    assert cl.lane_jin_toml(path, ccjin) == expected


@pytest.mark.parametrize("present,expected", [(False, 127), (True, 0)], ids=["narrow", "complete"])
def test_ccjin_zit(tmp_path, monkeypatch, capsys, present, expected):
    repo, folder = tmp_path / "repo", tmp_path / "folder"
    (repo / "pkg").mkdir(parents=True)
    (folder / "pkg").mkdir(parents=True)
    for path in (repo / "jin.toml", repo / "pkg/jin.toml", folder / "jin.toml"):
        path.touch()
    if present:
        (folder / "pkg/jin.toml").touch()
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


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
