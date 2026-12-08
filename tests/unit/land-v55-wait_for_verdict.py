"""G7 commands and comment-only batch handling."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_wait_for_verdict", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(dir=Path("/team"), repo=Path("/repo"), integration="integration")
    rec = {"base": "BASE", "changed": ["a.py", "shared.py", "b.py"], "batch": [
        {"change_id": "A", "commit": "CA", "changed": ["a.py", "shared.py"]},
        {"change_id": "B", "commit": "CB", "changed": ["b.py", "shared.py"]}]}
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec.get("batch", [rec]), raising=False)
    monkeypatch.setattr(cl, "comment_only_squash", Mock(side_effect=lambda team, commit, base=None: commit == "CA"))
    monkeypatch.setattr(cl, "no_build_label", lambda reason: "comment-only: no build, no tests")
    monkeypatch.setattr(cl, "g7_commands", Mock(return_value=[{"step": "integration"}]))
    monkeypatch.setattr(cl, "save_record", Mock(side_effect=lambda path, rec: None))
    monkeypatch.setattr(cl, "publish_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_landing", Mock())
    monkeypatch.setattr(cl, "rebuild_landed_docs", Mock(), raising=False)
    monkeypatch.setattr(cl, "stamp_in_landing", Mock(), raising=False)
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


SINGLE = {"base": "BASE", "change_id": "A", "commit": "CA", "changed": ["a.py"]}
IN = (Path("/integration"), Path("/cfg"), "land-change")
TIP_CHECK = [("TIP", "BASE")]


# history, batch?, comment-only member commits, base-to-tip answer -> publish_landing kwargs, publish_batch kwargs,
# G7's changed files, no_build on rec, no_build on each member, the base-to-tip calls
@pytest.mark.parametrize("history, batch, cheap, whole, landing, batched, g7, rec_label, labels, checks", [
    pytest.param("ccwuji", False, {"CA"}, True, {"comments_only": True}, None, None, True, [True], TIP_CHECK,
                 id="ccwuji-single-published"),
    pytest.param("ccwuji", False, {"CA"}, False, None, None, ["a.py"], False, [False], TIP_CHECK,
                 id="ccwuji-single-whole-diff-code"),
    pytest.param("ccwuji", True, {"CA", "CB"}, True, None, {"comments_only": True}, None, True, [True, True],
                 TIP_CHECK, id="ccwuji-batch-published"),
    pytest.param("ccwuji", True, {"CA", "CB"}, False, None, None, ["a.py", "shared.py", "b.py"], False,
                 [False, False], TIP_CHECK, id="ccwuji-batch-whole-diff-code"),
    pytest.param("jj", False, {"CA"}, False, {}, None, None, True, [True], [], id="jj-single"),
    pytest.param("jj", True, {"CA", "CB"}, False, None, {}, None, True, [True, True], [], id="jj-batch"),
])
def test_publish_when_whole_diff_comment_only(setup, monkeypatch, capsys, history, batch, cheap, whole, landing,
                                              batched, g7, rec_label, labels, checks):
    team, rec = setup
    rec = rec if batch else dict(SINGLE)
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: history)
    monkeypatch.setattr(cl, "out", Mock(side_effect=lambda repo, *args: "TIP" if (repo, *args) == (
        Path("/repo"), "rev-parse", "refs/heads/integration") else "WRONG"))
    cl.comment_only_squash.side_effect = lambda team, commit, base=None: commit in cheap if base is None else whole
    cl.wait_for_verdict(team, None if batch else "A", rec, *IN)
    assert [c.args[1:] for c in cl.comment_only_squash.call_args_list if len(c.args) > 2] == checks
    assert cl.publish_landing.call_args_list == ([] if landing is None else [((team, "A", rec, *IN), landing)])
    assert cl.publish_batch.call_args_list == ([] if batched is None else [((team, rec, *IN), batched)])
    assert cl.g7_commands.call_args_list == ([] if g7 is None else [((team, IN[0], "BASE", g7), {})])
    assert ("no_build" in rec) is rec_label
    assert ["no_build" in m for m in cl.landing_members(rec)] == labels
    if batch and g7:
        assert "batch: 2 squashes wait for one verdict: A B" in capsys.readouterr().out


@pytest.mark.parametrize("batch,comments", [(False, False), (False, True), (True, False), (True, True)],
                         ids=["single-g7", "single-comment", "batch-g7", "batch-comments"])
def test_stamp_before_verdict_or_publish(setup, batch, comments):
    team, batch_rec = setup
    rec = batch_rec if batch else {"base": "BASE", "change_id": "A", "commit": "CA", "changed": ["a.py"]}
    cl.comment_only_squash.side_effect = None
    cl.comment_only_squash.return_value = comments
    calls = Mock()
    calls.attach_mock(cl.stamp_in_landing, "stamp")
    destination = cl.publish_batch if batch and comments else cl.publish_landing if comments else cl.g7_commands
    calls.attach_mock(destination, "next")
    folder, cfg = Path("/integration"), Path("/cfg")

    cl.wait_for_verdict(team, None if batch else "A", rec, folder, cfg, "land-change")

    cl.stamp_in_landing.assert_called_once_with(team, rec, folder, cfg)
    assert [call[0] for call in calls.mock_calls] == ["stamp", "next"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
