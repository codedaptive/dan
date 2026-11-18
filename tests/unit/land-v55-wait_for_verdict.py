"""G7 commands and comment-only batch handling."""
import copy
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_wait_for_verdict", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(dir=Path("/team"))
    rec = {"base": "BASE", "changed": ["a.py", "shared.py", "b.py"], "batch": [
        {"change_id": "A", "commit": "CA", "changed": ["a.py", "shared.py"]},
        {"change_id": "B", "commit": "CB", "changed": ["b.py", "shared.py"]}]}
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec.get("batch", [rec]), raising=False)
    monkeypatch.setattr(cl, "comment_only_squash", Mock(side_effect=lambda team, commit: commit == "CA"))
    monkeypatch.setattr(cl, "no_build_label", lambda reason: "comment-only: no build, no tests")
    monkeypatch.setattr(cl, "g7_commands", Mock(return_value=[{"step": "integration"}]))
    monkeypatch.setattr(cl, "save_record", Mock(side_effect=lambda path, rec: None))
    monkeypatch.setattr(cl, "publish_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_landing", Mock())
    return team, rec


def test_excludes_paths_changed_only_by_comment_member(setup, capsys):
    team, rec = setup
    cl.wait_for_verdict(team, None, rec, Path("/integration"), Path("/cfg"), "land-change")
    cl.g7_commands.assert_called_once_with(team, Path("/integration"), "BASE", ["shared.py", "b.py"])
    assert rec["batch"][0]["no_build"] == "comment-only: no build, no tests"
    assert rec["g7"] == [{"step": "integration"}]
    cl.save_record.assert_called_once_with(team.dir / cl.LANDING_FILE, {
        "base": "BASE", "changed": ["a.py", "shared.py", "b.py"],
        "batch": [{"change_id": "A", "commit": "CA", "changed": ["a.py", "shared.py"],
                   "no_build": "comment-only: no build, no tests"},
                  {"change_id": "B", "commit": "CB", "changed": ["b.py", "shared.py"]}],
        "g7": [{"step": "integration"}]})
    cl.publish_batch.assert_not_called()
    assert "batch: 2 squashes wait for one verdict: A B" in capsys.readouterr().out


def test_all_comment_members_publish_batch_without_g7(setup):
    team, rec = setup
    cl.comment_only_squash.return_value = True
    cl.comment_only_squash.side_effect = None
    cl.wait_for_verdict(team, None, rec, Path("/integration"), Path("/cfg"), "land-change")
    assert rec["no_build"] == "comment-only: no build, no tests"
    assert all(m["no_build"] == "comment-only: no build, no tests" for m in rec["batch"])
    cl.g7_commands.assert_not_called()
    cl.save_record.assert_called_once_with(team.dir / cl.LANDING_FILE, {
        "base": "BASE", "changed": ["a.py", "shared.py", "b.py"],
        "batch": [{"change_id": "A", "commit": "CA", "changed": ["a.py", "shared.py"],
                   "no_build": "comment-only: no build, no tests"},
                  {"change_id": "B", "commit": "CB", "changed": ["b.py", "shared.py"],
                   "no_build": "comment-only: no build, no tests"}],
        "no_build": "comment-only: no build, no tests"})
    cl.publish_batch.assert_called_once_with(team, rec, Path("/integration"), Path("/cfg"), "land-change")


def test_single_comment_record_uses_single_publish(setup):
    team, _ = setup
    rec = {"change_id": "A", "commit": "CA", "base": "BASE", "changed": ["a.py"]}
    cl.wait_for_verdict(team, "A", rec, Path("/integration"), Path("/cfg"), "land-change")
    assert rec["no_build"] == "comment-only: no build, no tests"
    cl.publish_landing.assert_called_once_with(team, "A", rec, Path("/integration"), Path("/cfg"), "land-change")
    cl.publish_batch.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
