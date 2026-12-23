# codechi:test zit
import json
from io import StringIO
from pathlib import Path

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.hooks.session import Session
from dan.hooks.zone_guard.mode_start import mode_start
from dan.model.handoff import Handoff
from dan.program.hooks import LocalPorts


def test_mode_start_files_memory(tmp_path):
    team = tmp_path / "team-x"
    home = team / "team"
    home.mkdir(parents=True)
    (home / "team.json").write_text(json.dumps({"lanes": {"widget": {"path": "packages/widget"}}}))
    manifest = tmp_path / "example.toml"
    manifest.write_text('product = "example"\n[memory]\nbackend = "files"\n')
    TeamMemoryFiles(LocalFiles(), home).write_handoff(Handoff("widget", "2026-12-15", "stored handoff"))
    env = {"HOME": str(tmp_path), "CODETEAM_HOME": str(tmp_path / "tools"),
           "CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": "widget",
           "CODETEAM_ZONE": "packages/widget", "CODETEAM_SWT": str(team / "workcrews/widget/repo")}
    stdout = StringIO()
    ctx = Session(LocalPorts(env), env, root=Path("/"), cwd=str(tmp_path), python="python3",
                  parent_pid=123, stdin=StringIO(), stdout=stdout, stderr=StringIO())
    assert mode_start(ctx, {"source": "startup"}) is None
    text = stdout.getvalue()
    assert "Your handoff (2026-12-15)" in text
    assert f"codeteam2 handoff {manifest} --read" in text
    assert "reports/handoff.md" not in text
