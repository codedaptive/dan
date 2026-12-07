"""ZIT and wo-cut include files covered by a zone's ccjin checks."""
import importlib
import json
import os
import subprocess
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_zit_covers")


@pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only")
@pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed")
@pytest.mark.parametrize("ccjin,covers,expected,run_fails,exit_code,path_lane", [
    (True, ["lib", "app"], {"lib/x.py": True, "zone/zone.mk": False,
                             "zone/zone_tool/run.py": False, "zone/other.txt": False}, False, 0, False),
    (True, ["zone/zone*"], {"lib/x.py": False, "zone/zone.mk": True,
                             "zone/zone_tool/run.py": True, "zone/other.txt": False}, False, 0, False),
    (True, ["lib"], {"lib/x.py": True, "zone/zone.mk": False,
                      "zone/zone_tool/run.py": False, "zone/other.txt": False}, True, 3, False),
    (False, ["lib"], {"lib/x.py": False}, False, 0, False),
    (True, ["app/package"], {".gitignore": True, "LICENSE": True}, False, 0, False),
    (True, ["pkg/src", "lib"], {"pkg/src/a.py": True, "lib/x.py": True}, False, 0, True),
], ids=["missing-covered-file-runs", "glob-cover-expands", "narrowed-after-failing-run", "no-ccjin-unchanged",
        "package-root-files", "path-lane"])
def test_zit_widens_to_check_covers(tmp_path, monkeypatch, capsys, ccjin, covers, expected, run_fails, exit_code,
                                    path_lane):
    ticket = os.environ.get("CODETEAM_BUILDQ_TICKET")
    with setup.v55_team(tmp_path, cl) as team:
        if ticket:
            monkeypatch.setenv("CODETEAM_BUILDQ_TICKET", ticket)
        monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
        team, seen = setup.covers_team(cl, team, tmp_path, monkeypatch, ccjin, covers, expected, run_fails, path_lane)
        cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="covers", paths=None, staff_as_orc=False))
        request = Path(team.wo("covers")["tree"])
        cfg = cl.jj_config(team)
        (request / ("pkg/a.txt" if path_lane else "app/a.txt")).write_text("joined change\n")
        cl.codeteam_jj._jj(["commit", "-m", "app change"], request, cfg, None)
        cl.cmd_join(team, SimpleNamespace(wo="covers"))
        folder = team.root / "zwt/app"
        before = cl.codeteam_jj._jj(["sparse", "list"], folder, cfg, None).stdout
        if not path_lane:
            assert not (folder / (".gitignore" if covers == ["app/package"] else "lib/x.py")).exists()
        capsys.readouterr()
        try:
            cl.cmd_zit(team, SimpleNamespace(zone="app"))
            actual_exit = 0
        except SystemExit as error:
            actual_exit = error.code
        output = capsys.readouterr().out
        after = cl.codeteam_jj._jj(["sparse", "list"], folder, cfg, None).stdout
        assert after == before
        assert actual_exit == exit_code, output
        assert f'zit app: {"FAIL" if exit_code else "PASS"}' in output
        assert json.loads(seen.read_text()) == expected
        if path_lane:
            calls = [json.loads(line) for line in (tmp_path / "argv.jsonl").read_text().splitlines()]
            assert ["status", "pkg-zone", "--json"] in calls


@pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only")
@pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed")
@pytest.mark.parametrize("ccjin,covers,paths,expected", [
    (True, ["lib"], None, ["lib/x.py"]),
    (True, ["lib", "zone/zone*"], ["app"], ["lib/x.py", "zone/zone.mk", "zone/zone_tool/run.py"]),
    (True, ["app/package"], None, [".gitignore", "LICENSE"]),
    (False, ["lib"], None, []),
], ids=["directory-whole", "directory-and-glob-path-cut", "package-roots", "no-ccjin"])
def test_cut_and_widen_hold_covered_files(tmp_path, monkeypatch, capsys, ccjin, covers, paths, expected):
    ticket = os.environ.get("CODETEAM_BUILDQ_TICKET")
    with setup.v55_team(tmp_path, cl) as team:
        if ticket:
            monkeypatch.setenv("CODETEAM_BUILDQ_TICKET", ticket)
        team, _ = setup.covers_team(cl, team, tmp_path, monkeypatch, ccjin, covers,
                                    {name: True for name in expected})
        cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="covers", paths=paths, staff_as_orc=False))
        rec = team.wo("covers")
        folder = Path(rec["tree"])
        for name in expected:
            assert name in rec["paths"]
            assert (folder / name).is_file()
        if not ccjin:
            assert "lib/x.py" not in rec["paths"]
        run = subprocess.run(["ccjin", "run"], cwd=folder, capture_output=True, text=True)
        assert run.returncode == 0, run.stdout + run.stderr
        cl.cmd_folder_widen(team, SimpleNamespace(wo="covers", tree=rec["tree"], check=True))
        assert "nothing missing" in capsys.readouterr().out


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
