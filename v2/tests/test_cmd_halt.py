"""Halt cleans only the halted team's disposable zone folders."""

import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import integration_module
from codeteam2.cli.cmd_halt import cmd_halt
from codeteam2.team import Team
from codeteam2.team.load_v1 import v1

pytestmark = integration_module


@pytest.mark.parametrize(
    ("case", "v55"),
    [
        pytest.param("halted-build-output", False, id="v54-build-output"),
        pytest.param("source-and-ledger", False, id="source-and-ledger"),
        pytest.param("other-team", False, id="other-team"),
        pytest.param("halted-build-output", True, id="v55-build-output"),
        pytest.param("someone-inside", False, id="someone-inside"),
        pytest.param("not-own-work-tree", False, id="not-own-work-tree"),
    ],
)
def test_cmd_halt(tmp_path, monkeypatch, capsys, case, v55):
    roots = [tmp_path / "halted", tmp_path / "other"]
    teams = []
    zones = []
    for root in roots:
        root.mkdir()
        manifest = root / "team.toml"
        manifest.write_text(
            'product = "fixture"\n'
            f'repo = {json.dumps(str(root / "repo"))}\n'
            f'worktree_root = {json.dumps(str(root))}\n'
            'repo_name = "fixture"\nbase = "main"\n'
            '[[lanes]]\nname = "alpha"\npath = "."\n'
            '[[lanes]]\nname = "beta"\npath = "."\n'
            f'[land]\nv55 = {str(v55).lower()}\n'
        )
        team = Team(manifest)
        team.poll_s = 0
        team.t.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "."}, "beta": {"path": "."}}}))
        teams.append(team)
        team_zones = [root / "workcrews" / lane / f"fixture-exchange-{lane}"
                      for lane in ("alpha", "beta")]
        if v55:
            team_zones += [root / "zwt" / lane for lane in ("alpha", "beta")]
        zones.append(team_zones)
        for lane in ("alpha", "beta"):
            ledger = root / "workcrews" / lane / "ledger" / "orders" / "order.txt"
            ledger.parent.mkdir(parents=True, exist_ok=True)
            ledger.write_bytes(b"ledger contents\n")
        for zone in team_zones:
            zone.mkdir(parents=True)
            env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
            env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
            # not-own-work-tree: the halted team's first zone sits inside a repo at its lane folder.
            enclosed = case == "not-own-work-tree" and zone == zones[0][0]
            for args in (
                ("init", "-q"),
                ("add", "source.txt"),
                ("-c", "user.name=Fixture", "-c", "user.email=fixture@local",
                 "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "source"),
            ):
                if args[0] == "add":
                    (zone / "source.txt").write_bytes(b"tracked source\n")
                subprocess.run(["git", *args], cwd=zone.parent if enclosed and args[0] == "init" else zone,
                               env=env, check=True, capture_output=True)
            for place in (zone, zone.parent) if enclosed else (zone,):
                for output in ("cargo-target", "target", ".build"):
                    (place / output).mkdir()
                    (place / output / "artifact").write_bytes(b"build output\n")

    if case == "someone-inside":
        monkeypatch.setattr(v1, "_someone_inside", lambda folder: Path(folder) == zones[0][0])
    rt = SimpleNamespace(workspace=lambda create=False: None)
    cmd_halt(teams[0], rt, SimpleNamespace(reason="test halt", wait=0, grace=0))

    if case == "halted-build-output":
        assert [str(zone / output) for zone in zones[0] for output in ("cargo-target", "target", ".build")
                if (zone / output).exists()] == []
    elif case == "source-and-ledger":
        assert [(zone / "source.txt").read_bytes() for zone in zones[0]] == [b"tracked source\n"] * 2
        assert [(roots[0] / "workcrews" / lane / "ledger" / "orders" / "order.txt").read_bytes()
                for lane in ("alpha", "beta")] == [b"ledger contents\n"] * 2
    elif case in ("someone-inside", "not-own-work-tree"):
        kept = {"workcrews/alpha/fixture-exchange-alpha/" + output + "/artifact"
                for output in ("cargo-target", "target", ".build")}
        if case == "not-own-work-tree":
            kept |= {"workcrews/alpha/" + output + "/artifact" for output in ("cargo-target", "target", ".build")}
        assert {path.relative_to(roots[0]).as_posix() for path in roots[0].rglob("artifact")} == kept
        if case == "someone-inside":
            assert [line for line in capsys.readouterr().out.splitlines()
                    if "left build output" in line and str(zones[0][0]) in line] != []
    else:
        assert [(zone / output / "artifact").read_bytes() for zone in zones[1]
                for output in ("cargo-target", "target", ".build")] == [b"build output\n"] * 6
