"""G7 commands and comment-only batch handling."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_wait_for_verdict", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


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
    monkeypatch.setattr(cl, "rebuild_landed_docs", Mock(), raising=False)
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


def test_comment_only_landing_publishes_without_g7(setup):
    # No G7 ran on this tree, so publish_landing gets no g7_passed and records no ccjin-proven (SPEC v5.5 §11).
    team, _ = setup
    rec = {"base": "BASE", "change_id": "A", "commit": "CA"}
    cl.wait_for_verdict(team, "A", rec, Path("/integration"), Path("/cfg"), "land-change")
    assert cl.publish_landing.call_args_list == [
        ((team, "A", rec, Path("/integration"), Path("/cfg"), "land-change"), {})]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
