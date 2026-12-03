"""ZIT and wo-cut include files covered by a zone's ccjin checks."""
import importlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_zit_covers")


def prepare(team, tmp_path, monkeypatch, ccjin, covers, expected, run_fails=False, path_lane=False):
    roots = '["jin.toml"]' if ccjin else '[]'
    lane = ('path = "pkg"\nowns = ["pkg"]\n' if path_lane else
            'path = "."\nowns = ["app"]\njin_checks = { zone = ["app-zone"] }\n')
    team.manifest.write_text(
        f'repo = {json.dumps(str(team.repo))}\nworktree_root = {json.dumps(str(team.root))}\n'
        f'[land]\nv55 = true\nseed_index = false\nroot_files = {roots}\n'
        '[env]\nCODETEAM_KINDS_BY_NAME = "1"\n'
        f'[[lanes]]\nname = "app"\n{lane}'
    )
    team = cl.Team(team.manifest)
    (team.repo / "jin.toml").write_text(
        '[[check]]\nid = "app-zone"\nkind = "command"\nlevel = "zone"\n'
        f'run = ["true"]\ncovers = {json.dumps(covers)}\n'
    )
    for name in ("lib/x.py", "zone/zone.mk", "zone/zone_tool/run.py", "zone/other.txt",
                 ".gitignore", "LICENSE", "pkg/src/a.py", "pkg/jin.toml", "pkg/a.txt"):
        path = team.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# seed\n")
    (team.repo / "pkg/jin.toml").write_text('[[check]]\nid = "pkg-zone"\nlevel = "zone"\nrun = ["true"]\n')
    seen = tmp_path / "seen.json"
    test = team.repo / "app/tests/integration/test_probe.py"
    test.parent.mkdir(parents=True)
    test.write_text('from pathlib import Path\nimport json\ndef test_probe():\n'
                    '    name = "lib/x." + "py"\n'
                    f'    Path({str(seen)!r}).write_text(json.dumps({{name: Path(name).is_file()}}))\n')
    setup.git_out(team.repo, "add", ".")
    setup.git_out(team.repo, "commit", "-qm", "seed covered files")
    setup.git_out(team.repo, "branch", "-f", "integration", "HEAD")
    setup.git_out(team.repo, "branch", "-f", "landing", "HEAD")
    fake_dir = tmp_path / "fake-bin"
    fake_dir.mkdir()
    fake = fake_dir / "ccjin"
    fake.write_text(f'''#!/usr/bin/env python3
import json, pathlib, sys
args = sys.argv[1:]
with pathlib.Path({str(tmp_path / "argv.jsonl")!r}).open("a") as log:
    log.write(json.dumps(args) + "\\n")
if args[0] == "status":
    print(json.dumps({{"checks": [{{"id": "app-zone", "level": "zone", "covers": {covers!r}}}], "problems": []}}))
    sys.exit(0)
if args[0] == "run":
    seen = {{p: pathlib.Path(p).is_file() for p in {list(expected)!r}}}
    pathlib.Path({str(seen)!r}).write_text(json.dumps(seen))
    for path in {[p for p, present in expected.items() if present]!r}:
        if not seen[path]:
            print(f"ccjin: check app-zone covers {{path}}, which this folder left out")
            sys.exit(2)
    sys.exit({2 if run_fails else 0})
sys.exit(2)
''')
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f'{fake_dir}{os.pathsep}{os.environ["PATH"]}')
    return team, seen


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
        team, seen = prepare(team, tmp_path, monkeypatch, ccjin, covers, expected, run_fails, path_lane)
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
@pytest.mark.parametrize("ccjin,expected", [(True, True), (False, False)],
                         ids=["package-root-files-in-cut", "no-ccjin-cut-unchanged"])
def test_wo_cut_includes_covered_root_files(tmp_path, monkeypatch, ccjin, expected):
    ticket = os.environ.get("CODETEAM_BUILDQ_TICKET")
    with setup.v55_team(tmp_path, cl) as team:
        if ticket:
            monkeypatch.setenv("CODETEAM_BUILDQ_TICKET", ticket)
        team, _ = prepare(team, tmp_path, monkeypatch, ccjin, ["app/package"], {})
        cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="covers", paths=None, staff_as_orc=False))
        rec = team.wo("covers")
        folder = Path(rec["tree"])
        for name in (".gitignore", "LICENSE"):
            assert (folder / name).is_file() is expected
            assert (name in rec["paths"]) is expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
