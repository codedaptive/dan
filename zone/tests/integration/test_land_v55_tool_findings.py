"""Tool findings through the real store, security router and findings-count CLI."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)


@pytest.fixture
def tool_team(tmp_path, monkeypatch):
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "socket"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "build-queue"))
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("HOME", str(tmp_path))
    loader = importlib.machinery.SourceFileLoader("cl_tool_findings_zit", str(ROOT / "bin/codeteam-land"))
    cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(cl)
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
        '[[lanes]]\nname = "app"\npath = "app"\n'
        '[[lanes]]\nname = "cli"\npath = "cli"\n'
        '[land]\nv55 = true\nseed_index = false\norchestrator = "Skippy"\nnotify = "true"\n'
    )
    team = cl.Team(manifest)
    team.notify = Mock()
    findings = team.dir / "findings"
    findings.mkdir()
    (findings / "W1.json").write_text(json.dumps([
        {"id": "W1#1", "by": "Kong", "kind": "comment", "what": "Reason: comment-false. x"}
    ]))
    return cl, team, manifest


def test_tool_and_reviewer_findings_are_counted_and_security_routed(tool_team, tmp_path):
    cl, team, manifest = tool_team
    report = '''{"exit":1,"findings":[
      {"rule":"style2_x","kind":"quality","severity":"error","path":"cli/b.py","line":8,"what":"bad"},
      {"rule":"secret2_x","kind":"security","severity":"error","path":"app/a.py","line":3,"what":"leak"},
      {"rule":"secret2_x","kind":"security","severity":"error","path":"app/a.py","line":9,"what":"leak"},
      {"severity":"warning"}
    ]}'''
    assert cl.record_tool_findings(team, report, "W1") == ["W1#2", "W1#3"]
    rows = json.loads((team.dir / "findings/W1.json").read_text())
    assert [(row["id"], row["kind"], row["state"], row.get("zone")) for row in rows[1:]] == [
        ("W1#2", "quality", "refused", "cli"), ("W1#3", "security", "open", "app")]
    assert len(team.notify.call_args_list) == 2
    request, note = team.notify.call_args_list
    assert request.args[0:2] == ("Coord-app", "REQUEST")
    assert "FIX-FORWARD W1#3" in request.args[2]
    assert f"codeteam-land {manifest} squash app --fixes W1#3" in request.args[2]
    assert note.args[0:2] == ("Skippy", "NOTE")
    assert "SECURITY W1#3" in note.args[2]
    result = subprocess.run(
        [sys.executable, str(ROOT / "bin/codeteam-land"), str(manifest), "findings-count", "--json"],
        cwd=tmp_path, env=os.environ.copy(), stdin=subprocess.DEVNULL, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == {
        "total": 3, "findings": 3, "sent_back": 0,
        "kind": {"comment": 1, "quality": 1, "security": 1},
        "reason": {"comment-false": 1, "style2_x": 1, "secret2_x": 1},
        "by": {"Kong": 1, "Temperare": 2},
    }
