import importlib
import json
import os
from types import SimpleNamespace

import pytest


base = importlib.import_module("land-v55-setup")
cl = base.load_entry("cl_fixes_on_main_real", run=None)
no_seat = base.no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


@pytest.fixture
def world(ccwuji_sandbox, tmp_path, monkeypatch, capsys):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setenv("HOME", str(tmp_path))
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), remote="remote.git")
    command(repo, "git", "config", "codeteam.publishPush", "false")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        + ''.join(f'[[lanes]]\nname = "{z}"\npath = "{z}"\ntest = "true"\n' for z in ("a", "b"))
                        + '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\nnotify = "true"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team)
    (team.root / "zwt").mkdir(parents=True, exist_ok=True)
    for zone in ("a", "b"):
        ccwuji(repo, "folder", "zone", zone, str(team.root / "zwt" / zone), "--actor", "test")
    base = command(repo, "git", "rev-parse", "main")
    cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
    (team.dir / "findings").mkdir(parents=True, exist_ok=True)
    (team.dir / "findings" / "f.json").write_text(json.dumps([
        {"id": f"f#{i}", "state": "open", "fixed_by": None} for i in range(1, 5)]))
    cjin = tmp_path / ".local" / "bin" / "cjin"
    cjin.parent.mkdir(parents=True)
    cjin.write_text("#!/bin/sh\nprintf '%s\\n' '{\"exit\": 0, \"tests\": [], \"refusal\": null, \"remaining\": 0}'\n")
    cjin.chmod(0o755)
    monkeypatch.setenv("PATH", f"{cjin.parent}{os.pathsep}{os.environ.get('PATH', '')}")

    def invoke(*args):
        try:
            result = cl.main([str(manifest), *args])
        except SystemExit as exc:
            return exc.code
        return 0 if result is None else result

    def work(zone, name):
        request = tmp_path / name
        ccwuji(repo, "folder", "request", zone, name, str(request), "--paths", zone, "--actor", "test")
        (request / zone / "file").write_text(f"{name}\n")
        ccwuji(request, "save", name)
        ccwuji(request, "join")

    def squash(zone, *fixes):
        capsys.readouterr()
        args = ["squash", zone, "-m", f"{zone} work"]
        for finding in fixes:
            args += ["--fixes", finding]
        assert invoke(*args) == 0
        lines = capsys.readouterr().out.splitlines()
        return next(line.split()[1:3] for line in lines if line.startswith(("squash ", "rework ")))

    def land(change, commit):
        assert invoke("approve", change, commit) == 0
        assert invoke("land-change", change) == 0
        tip = command(repo, "git", "rev-parse", "integration")
        ccwuji(repo, "evidence", "add", "g7-passed", tip, "--actor", "codeteam-land")

    def publish(change):
        capsys.readouterr()
        assert invoke("land-verdict", change, "pass") == 0
        return capsys.readouterr().out

    def finding(fid):
        rows = json.loads((team.dir / "findings" / "f.json").read_text())
        return next(row for row in rows if row["id"] == fid)

    return SimpleNamespace(repo=repo, team=team, base=base, command=command, work=work, squash=squash,
                           land=land, publish=publish, finding=finding)


