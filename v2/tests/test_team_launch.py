"""codeteam v2 tests: the exports Team's launch scripts write for each kind of seat (unit), a resume needs its
transcript under the launch cwd, a script written with HOME elsewhere expands ~ under that HOME and names no other
home, and a seat's env carries v1's launch flags and settings. The integration functions read and write real files."""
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
    """The `export` lines of the launch script v2 writes for one session: a landing lane keeps its own
    CARGO_INCREMENTAL, every session gets zone.mk and only a lane its walls, and a lane names its ledger folder."""

    def stub(self, d):
        d = Path(d)
        (d / "launch").mkdir(exist_ok=True)
        return SimpleNamespace(isolate=False, m={}, home=d, root=d, team_file=d / "team.json", manifest="/m.toml",
                               env={}, ledger=lambda n: d / "ledger" / n, compact_window_of=lambda n: None,
                               effort_of=lambda n: None, lane_dir=lambda n: d, cmd=lambda v: f"codeteam {v}",
                               expand=lambda v: v, scratchpad=lambda n: d / "scratch" / n, ex_wt=lambda: d)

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


@integration_module
@pytest.mark.parametrize("key,kind,display", [("orc", "staff", "Orc-Fixture"), ("alpha", "lane", "Coord-alpha")])
def test_seat_env_shape(tmp_path, monkeypatch, key, kind, display):
    from codeteam2.team import CT_HOME, v1

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fixture"\nrepo = "{tmp_path}/repo"\nworktree_root = "{tmp_path}/team"\n'
        'repo_name = "fixture"\nbase = "main"\nmodel = "test-model"\npermission_mode = "acceptEdits"\n'
        'orc_agent = "test-agent"\nlane_coder = "test-agent"\n'
        '[[lanes]]\nname = "alpha"\npath = "pkg/alpha"\n[v2]\nmcp = false\nstatus_lists = false\n'
    )
    team = Team(manifest)
    t = team.t
    t.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "pkg/alpha"}}}))
    result = team.seat_env(Session(key, display, kind, key, tmp_path))
    assert set(result) == {"flags", "exports", "settings"}
    prefix = v1.launch_flags(t, key, "test-agent", "acceptEdits", "test-model")
    assert result["flags"][:len(prefix)] == prefix
    assert result["flags"][len(prefix)] == "--settings"
    assert json.loads(result["flags"][len(prefix) + 1]) == result["settings"]
    assert result["settings"] == v1.launch_settings(t, key, display)
    exports = result["exports"]
    assert isinstance(exports, list) and all(isinstance(row, list) and len(row) == 2 for row in exports)
    assert ["CODETEAM_RUNTIME", "herdr"] in exports
    assert ["HERDR_AGENT", "claude"] in exports
    assert ["MAKEFILES", str(CT_HOME / "zone" / "zone.mk")] in exports
    assert any(name == "PATH" and value.endswith(":/opt/homebrew/bin:$HOME/.local/bin:$PATH")
               for name, value in exports)
    assert ["CLAUDE_CODE_TASK_LIST_ID", None] in exports
    assert (["CODETEAM_ZONE", "pkg/alpha"] in exports) == (kind == "lane")
    if kind == "staff":
        assert not any(name == "CODETEAM_ZONE" for name, _ in exports)
