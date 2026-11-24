"""Successful joins remove request folders before zone integration runs."""
import importlib
import json
import os
from pathlib import Path
import shlex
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


@pytest.fixture
def team(tmp_path):
    command = shlex.join(["test", "!", "-e", str(tmp_path / "fail-zit")])
    with setup.v55_team(tmp_path, cl, lane_extra=f'test = {json.dumps(command)}\n') as team:
        yield team


@pytest.mark.parametrize("case", ["join-removes", "g4-fail-cuts-new-folder"])
def test_join_removes_request_folder(team, tmp_path, capsys, case):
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
        (tmp_path / "fail-zit").write_text("fail\n")
        with pytest.raises(SystemExit) as failure:
            cl.cmd_zit(team, SimpleNamespace(zone="app"))
        assert failure.value.code == 3
        assert "zit app: FAIL" in capsys.readouterr().out.splitlines()
        expected_base = setup.git_out(team.repo, "rev-parse", "zone/app")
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


def test_zit_keeps_dirty_joined_folder_then_removes_test_records(team, capsys):
    args = SimpleNamespace(zone="app", wo="w", paths=None, staff_as_orc=False)
    assert cl.cmd_wo_cut(team, args) in (None, 0)
    rec = team.wo("w")
    tree = Path(rec["tree"])
    tracked = tree / "app" / "a.txt"
    tracked.write_text("committed work\n")
    subprocess.run([JJ, "commit", "-m", "request change"], cwd=tree,
                   env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))), check=True, capture_output=True, text=True)
    rec["joined"] = "2026-11-22 12:00"
    team.wo_file("w").write_text(json.dumps(rec))
    tracked.write_text("uncommitted work\n")
    capsys.readouterr()

    assert cl.cmd_zit(team, SimpleNamespace(zone="app")) in (None, 0)
    output = capsys.readouterr().out
    assert "kept w: uncommitted changes" in output
    assert "zit app: PASS" in output.splitlines()
    assert tree.is_dir()
    assert team.wo("w") == rec

    tracked.write_text("committed work\n")
    (tree / ".test-record-x.json").write_text('{"result":"PASS"}\n')
    assert cl.cmd_zit(team, SimpleNamespace(zone="app")) in (None, 0)
    assert "zit app: PASS" in capsys.readouterr().out.splitlines()
    assert not tree.exists()
    assert not team.wo_file("w").exists()
    retired = json.loads((team.dir / "wo" / "w.retired.json").read_text())
    assert retired["removed_by"] == "zit"
