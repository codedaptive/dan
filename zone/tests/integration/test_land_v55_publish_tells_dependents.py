"""Publication tells a package's path dependents using the real reach calculation."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock, patch

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="zone integration test"
)

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_publish_dependents", str(ROOT / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
sys.modules[loader.name] = cl
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"):
    loader.exec_module(cl)


def test_publish_tells_path_dependent_without_manifest_deps(tmp_path, monkeypatch):
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "agent.sock"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    (repo / "lib/src").mkdir(parents=True)
    (repo / "app").mkdir()
    (repo / "lib/Cargo.toml").write_text('[package]\nname = "lib"\nversion = "0.1.0"\n')
    (repo / "app/Cargo.toml").write_text(
        '[package]\nname = "app"\nversion = "0.1.0"\n[dependencies]\nlib = { path = "../lib" }\n'
    )
    (repo / "lib/src/outcome.rs").write_text("pub fn outcome() {}\n")
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
        'base = "main"\n[[lanes]]\nname = "lib"\npath = "lib"\n'
        '[[lanes]]\nname = "app"\npath = "app"\n[land]\nv55 = true\n'
    )
    team = cl.Team(manifest)
    team.notify = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "publish", Mock(return_value="target"))
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "base0"}))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "close_fixes", Mock(return_value=[]))
    monkeypatch.setattr(cl, "ask_review", Mock())
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    (team.dir / cl.LANDING_FILE).write_text("{}")
    rec = {"change_id": "change", "zone": "lib", "base": "base0", "changed": ["lib/src/outcome.rs"]}

    cl.publish_landing(team, "change", rec, repo, team.dir)

    team.notify.assert_called_once()
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Coord-app", "NOTE")
    for token in ("change", "zone/lib", "main", "target", "lib/src/outcome.rs"):
        assert token in text
