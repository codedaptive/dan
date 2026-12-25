# codechi:test rit
"""RIT: runtime Say.cmd_say joins loop cmd_say and director_report through the real CLI."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("channel", ["reports", "general"], ids=["save-report", "refuse-other-channel"])
def test_runtime_say_joins_loop_director_report(tmp_path: Path, channel: str) -> None:
    with tempfile.TemporaryDirectory(dir=tmp_path) as folder:
        isolated = Path(folder).resolve()
        home = isolated / "home"
        team = isolated / "throwaway team"
        director = "Director-Fixture"
        seat = team / "design" / director
        seat.mkdir(parents=True)
        (team / "repo").mkdir()
        (team / "team").mkdir()
        (home / "tmp").mkdir(parents=True)
        manifest = team / "fixture.toml"
        manifest.write_text(
            'product = "director-report-fixture"\n'
            f'worktree_root = {json.dumps(str(team))}\n'
            f'repo = {json.dumps(str(team / "repo"))}\n'
            'repo_name = "fixture"\nbase = "main"\nlocal_only = true\nisolate = true\n'
            '[[assistants]]\n'
            f'name = "{director}"\nagent = "director"\ntier = "design"\n',
            encoding="utf-8",
        )
        (team / "team" / "team.json").write_text(json.dumps({"lanes": {}}), encoding="utf-8")
        env = {
            "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.environ.get("PATH", "")]),
            "HOME": str(home),
            "TMPDIR": str(home / "tmp"),
            "XDG_CONFIG_HOME": str(home / "config"),
            "XDG_STATE_HOME": str(home / "state"),
            "XDG_CACHE_HOME": str(home / "cache"),
            "PYTHONPATH": os.pathsep.join([str(ROOT / "lib"), str(ROOT / "v2")]),
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "CODETEAM_SESSION": director,
            "CODETEAM_MANIFEST": str(manifest),
        }
        name = "2026-12-25-fixture.md"
        text = "# Director report\n\nSupplied text: 'quoted', \"double quoted\", café ✓.\n"
        result = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "codeteam"), "say", str(manifest),
             channel, director, "REPORT", name, text],
            cwd=seat, env=env, capture_output=True, text=True,
        )
        reports = seat / "ledger" / "reports"
        if channel == "reports":
            assert result.returncode == 0, result.stderr or result.stdout
            assert result.stderr == ""
            assert result.stdout.strip() == str(reports / name)
            assert sorted(reports.iterdir()) == [reports / name]
            assert (reports / name).read_bytes() == text.encode("utf-8")
            assert sorted(team.rglob("*.md")) == [reports / name]
        else:
            assert result.returncode != 0
            assert result.stderr.strip() == "REPORT is accepted only on the reports channel"
            assert result.stdout == ""
            assert not reports.exists()
            assert list(team.rglob("*.md")) == []
