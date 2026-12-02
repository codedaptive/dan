"""codeteam v2 tests: Team's launch scripts match v1's settings (unit), and a resume needs its transcript under
the launch cwd, and a script written with HOME elsewhere expands ~ under that HOME and names no other home.
The integration functions read and write real files."""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import integration_module
from codeteam2.team import Session, Team  # noqa: E402


@integration_module
@pytest.mark.parametrize("transcript_at_launch_cwd", [False, True], ids=["no-transcript", "transcript"])
def test_write_launch_script_resume_requires_transcript_at_launch_cwd(tmp_path, monkeypatch, transcript_at_launch_cwd):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    cwd = tmp_path / "zwt" / "alpha"
    other_cwd = tmp_path / "old-cwd"
    cwd.mkdir(parents=True)
    other_cwd.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fixture"\nrepo = {json.dumps(str(tmp_path / "repo"))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "team"))}\nrepo_name = "fixture"\nbase = "main"\n'
        '[[lanes]]\nname = "alpha"\npath = "."\n'
        '[v2]\nmcp = false\n'
    )
    team = Team(manifest)
    team.t.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": ".", "workdir": str(cwd)}}}))
    handoff = team.t.ledger("alpha") / "reports" / "handoff.md"
    handoff.parent.mkdir(parents=True, exist_ok=True)
    handoff.write_text("handoff")
    transcript_cwd = cwd if transcript_at_launch_cwd else other_cwd
    slug = re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(transcript_cwd))
    transcript = tmp_path / ".claude" / "projects" / slug / "sid-old.jsonl"
    transcript.parent.mkdir(parents=True)
    transcript.write_text("{}\n")

    path, sid = team.write_launch_script(Session("alpha", "Coord-alpha", "lane", "alpha", other_cwd),
                                         resume_sid="sid-old")
    lines = path.read_text().splitlines()
    assert shlex.split(next(line for line in lines if line.startswith("cd ")).split(" || ")[0]) == ["cd", str(cwd)]
    words = shlex.split(next(line for line in lines if line.startswith("exec ")))
    if transcript_at_launch_cwd:
        assert words[words.index("--resume") + 1] == "sid-old"
        assert sid == "sid-old"
    else:
        assert "--resume" not in words
        assert words[words.index("--session-id") + 1] == sid
        assert str(uuid.UUID(sid)) == sid
        assert sid != "sid-old"
        assert str(handoff) in words[-1]


@integration_module
@pytest.mark.parametrize("check", [
    pytest.param("env-expanded", id="env-expanded"),
    pytest.param("no-real-home", id="no-real-home"),
])
def test_write_launch_script_uses_isolated_home(request, check):
    from codeteam2.team import CT_HOME

    real_home = os.path.expanduser("~")
    temporary_home = tempfile.TemporaryDirectory(dir="/tmp")
    request.addfinalizer(temporary_home.cleanup)
    home = Path(temporary_home.name).resolve()
    (home / "team.toml").write_text(
        'product = "fixture"\nrepo = "~/repo"\nworktree_root = "~/team"\n'
        'repo_name = "fixture"\nbase = "main"\n'
        '[[lanes]]\nname = "alpha"\npath = "."\n'
        '[env]\nEXAMPLE_PATH = "~/e"\n[v2]\nmcp = false\n'
    )
    program = """
import json
from pathlib import Path
from codeteam2.team import Session, Team
home = Path.home()
team = Team(home / 'team.toml')
team.t.team_file.write_text(json.dumps({'lanes': {'alpha': {'path': '.'}}}))
path, _ = team.write_launch_script(Session('alpha', 'Coord-alpha', 'lane', 'alpha', home / 'team'))
print(path.read_text())
"""
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin:/opt/homebrew/bin",
           "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
    script = subprocess.run([sys.executable, "-c", program], env=env, cwd=home,
                            check=True, capture_output=True, text=True).stdout.replace(str(CT_HOME), "")
    if check == "env-expanded":
        assert f"export EXAMPLE_PATH={home / 'e'}" in script
    else:
        assert real_home not in script
        assert "/Users/bob" not in script


class LaunchParityTests(unittest.TestCase):
    """v2 launches sessions with the same Claude Code settings as v1 (bin/codeteam write_launch_script):
    this fails when v1 gains a setting v2 does not pass (2026-10-25: v1 added the 1-hour cache and the
    auto mode prose, which v2 had missed)."""

    def stub(self, d):
        d = Path(d)
        (d / "launch").mkdir(exist_ok=True)
        return SimpleNamespace(isolate=False, m={}, home=d, root=d, team_file=d / "team.json", manifest="/m.toml",
                               env={}, ledger=lambda n: d / "ledger" / n, compact_window_of=lambda n: None,
                               effort_of=lambda n: None, lane_dir=lambda n: d, cmd=lambda v: f"codeteam {v}",
                               expand=lambda v: v, scratchpad=lambda n: d / "scratch" / n, ex_wt=lambda: d)

    def test_settings_keys_match_v1(self):
        import json
        import shlex
        from codeteam2.team import Team, v1
        with tempfile.TemporaryDirectory() as d:
            t = self.stub(d)
            script = v1.write_launch_script(t, "orc", d, "Orc-Test", "", Path(d) / "role.md", "", "claude-sonnet-5-5",
                                            "sid", False)
            words = shlex.split([ln for ln in script.read_text().splitlines() if "--settings" in ln][0])
            v1_settings = json.loads(words[words.index("--settings") + 1])
            team = object.__new__(Team)
            team.t = t
            v2_settings = team.launch_settings("orc", "Orc-Test")
        self.assertEqual(set(v2_settings), set(v1_settings))
        self.assertEqual(v2_settings["promptCacheTtl"], v1_settings["promptCacheTtl"])
        self.assertEqual(v2_settings["autoMode"], v1_settings["autoMode"])

    def launch_exports(self, d, key, kind, land=False, env=None):
        """The `export NAME=value` lines of the launch script v2 writes for one session (land: the team lands with
        codeteam-land, so a lane has a zone folder and no standing worktree)."""
        import shlex
        from unittest.mock import patch
        from codeteam2.team import Session, v1
        t = self.stub(d)
        t.env = {} if env is None else env
        t.lab, t.isolate, t.repo_name, t.target = False, False, "repo", "main"
        t.m = {"land": {"enabled": True}} if land else {}
        team = object.__new__(Team)
        team.t, team.cfg, team.product, team.retry_watchdog = t, {"mcp": False}, "smoke", False
        team.dir = Path(d) / "v2"
        (team.dir / "launch").mkdir(parents=True, exist_ok=True)
        team.team_json = lambda: {"lanes": {"alpha": {"path": "pkg/alpha"}}}
        team.session_env = lambda k: {}
        team.ctx_env = lambda k, model: {}
        target = (Path(d), "Orc-Test" if key == "orc" else "Coord-alpha", "", Path(d) / "role.md", "", "")
        with patch.object(v1, "launch_target", return_value=target):
            path, _ = team.write_launch_script(Session(key, target[1], kind, key, Path(d)))
        out = {}
        for line in path.read_text().splitlines():
            if line.startswith("export ") and "=" in line:
                name, value = line[len("export "):].split("=", 1)
                out[name] = shlex.split(value)[0] if value else ""
        return out

    def test_landing_lane_keeps_session_incremental_setting(self):
        with tempfile.TemporaryDirectory() as d:
            exports = self.launch_exports(d, "alpha", "lane", land=True, env={"CARGO_INCREMENTAL": "1"})
        self.assertEqual(exports.get("CARGO_INCREMENTAL"), "1")

    def test_every_session_gets_zone_mk_and_only_a_lane_gets_its_walls(self):
        """An orchestrator's or a staff session's work order tree builds and tests through zone.mk too (Orc-Tessera
        #3953, 2026-11-12: an orc lead's tree had no zone targets until MAKEFILES was passed by hand). Only a lane
        names a lane worktree: CODETEAM_SWT is what turns the zone guard on."""
        from codeteam2.team import CT_HOME
        zone_mk = str(CT_HOME / "zone" / "zone.mk")
        with tempfile.TemporaryDirectory() as d:
            orc = self.launch_exports(d, "orc", "staff")
            lane = self.launch_exports(d, "alpha", "lane")
        self.assertEqual(orc.get("MAKEFILES"), zone_mk)
        self.assertNotIn("CODETEAM_SWT", orc)
        self.assertNotIn("CODETEAM_ZONE", orc)
        self.assertEqual(lane.get("MAKEFILES"), zone_mk)
        self.assertIn("CODETEAM_SWT", lane)
        self.assertEqual(lane.get("CODETEAM_ZONE"), "pkg/alpha")

    def test_a_lane_names_the_ledger_folder_the_patrol_reads(self):
        """zone-tool ledger writes in CODETEAM_LEDGER_ROOT whatever its cwd, so the launch script names the folder
        lane_ledger_dir gives the patrol: the lane folder on a team that lands, else the lane worktree (Orc-Tessera
        #4340, D481: rows written from a lane's ledger/ folder never reached the patrol). An orchestrator gets none."""
        with tempfile.TemporaryDirectory() as d:
            orc = self.launch_exports(d, "orc", "staff")
            standing = self.launch_exports(d, "alpha", "lane")
            lands = self.launch_exports(d, "alpha", "lane", land=True)
        self.assertNotIn("CODETEAM_LEDGER_ROOT", orc)
        self.assertEqual(standing.get("CODETEAM_LEDGER_ROOT"), standing.get("CODETEAM_SWT"))
        self.assertEqual(lands.get("CODETEAM_LEDGER_ROOT"), str(Path(d)))
