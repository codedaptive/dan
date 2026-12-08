"""One batch publication and per-member finalization."""
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import importlib
import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_publish_batch", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def setup(monkeypatch):
    class PublishRefused(Exception):
        position = "MOVED"
    team = SimpleNamespace(dir=Path("/team"), m={"base": "main"}, integration="integration", c=lambda key, default: default)
    rec = {"base": "BASE", "time": "TIME", "batch": [{"change_id": "A", "zone": "app", "position": "P1", "commit": "CA"}, {"change_id": "B", "zone": "lib", "position": "P2", "commit": "CB", "no_build": "comment-only"}]}
    jj = SimpleNamespace(publish=Mock(return_value="TARGET"), PublishRefused=PublishRefused, history=Mock(return_value="jj"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "reset_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "move_live_checkout", Mock())
    # Where G8 holds the approvals lock is land-v55-g8-window.py's; /team is no folder to lock in.
    monkeypatch.setattr(cl, "approvals_lock", lambda _team: nullcontext())
    events = []
    monkeypatch.setattr(cl, "mark_approval_published", Mock(side_effect=lambda team, zone, commit: events.append(("published", zone, commit))))
    monkeypatch.setattr(cl, "save_record", Mock(side_effect=lambda path, rec: events.append(("save", path, rec.copy()))))
    monkeypatch.setattr(cl, "publish_landing", Mock(side_effect=lambda team, change, rec, folder, cfg, step, recheck=True: events.append(("publish", change, rec.copy()))))
    return team, rec, jj, events


def test_moves_base_once_then_saves_and_publishes_each_member_in_order(setup):
    team, rec, jj, events = setup
    cl.publish_batch(team, rec, Path("/integration"), Path("/cfg"))
    jj.publish.assert_called_once_with(Path("/integration"), "main", "integration", "BASE", config=Path("/cfg"))
    cl.record_positions.assert_called_once_with(team, {"refs/heads/main": "TARGET"}, "publish")
    cl.move_live_checkout.assert_called_once_with(team, "BASE", "TARGET")
    assert [item.kwargs for item in cl.publish_landing.call_args_list] == [{"recheck": False}, {"recheck": False}]
    assert events == [
        ("published", "app", "CA"), ("published", "lib", "CB"),
        ("save", team.dir / cl.LANDING_FILE, {"change_id": "A", "zone": "app", "position": "P1", "commit": "CA", "base": "BASE", "time": "TIME", "review_commit": "CA"}),
        ("publish", "A", {"change_id": "A", "zone": "app", "position": "P1", "commit": "CA", "base": "BASE", "time": "TIME", "review_commit": "CA"}),
        ("save", team.dir / cl.LANDING_FILE, {"change_id": "B", "zone": "lib", "position": "P2", "commit": "CB", "no_build": "comment-only", "base": "BASE", "time": "TIME", "review_commit": "CB"}),
        ("publish", "B", {"change_id": "B", "zone": "lib", "position": "P2", "commit": "CB", "no_build": "comment-only", "base": "BASE", "time": "TIME", "review_commit": "CB"}),
    ]


def test_refused_publish_resets_batch_and_names_batch_retry(setup, monkeypatch):
    class Refused(Exception):
        pass

    def die(message, code):
        raise Refused(message, code)

    team, rec, jj, events = setup
    monkeypatch.setattr(cl, "die", die)
    jj.publish.side_effect = jj.PublishRefused("moved")
    with pytest.raises(Refused) as exc:
        cl.publish_batch(team, rec, Path("/integration"), Path("/cfg"))
    assert exc.value.args == (
        "publish refused: moved; integration reset to MOVED; once the orchestrator accepts the moved "
        "main (accept-positions), land the batch again from G6: land-change --all", cl.GATE,
    )
    cl.reset_batch.assert_called_once_with(team, rec, Path("/integration"), Path("/cfg"), origin="MOVED", step="land-verdict")
    assert events == []


def test_member_exit_is_saved_until_remaining_members_publish(setup):
    team, rec, jj, events = setup
    def publish(team, change, rec, folder, cfg, step, recheck=True):
        events.append(change)
        if change == "A":
            raise SystemExit(1)
    cl.publish_landing.side_effect = publish
    with pytest.raises(SystemExit) as exc:
        cl.publish_batch(team, rec, Path("/integration"), Path("/cfg"))
    assert exc.value.code == 1
    assert [event for event in events if isinstance(event, str)] == ["A", "B"]


@pytest.mark.parametrize("history,runs_ccjin,outcome,g7_passed", [
    ("ccwuji", True, None, True), ("ccwuji", True, "refused", True), ("ccwuji", True, "busy", True),
    ("ccwuji", False, None, False), ("jj", False, None, False), ("ccwuji", True, None, False),
], ids=["ccwuji", "ccwuji-refused", "ccwuji-busy", "ccwuji-no-ccjin", "jj", "ccwuji-no-g7-pass"])
def test_publish_batch_evidence(setup, monkeypatch, history, runs_ccjin, outcome, g7_passed):
    team, rec, jj, _ = setup
    team.repo = Path("/repo")
    cfg, folder = Path("/cfg"), Path("/integration")
    events = Mock()
    events.publish.return_value = "TARGET"
    error_type = type("JjError", (Exception,), {})
    if outcome:
        error = error_type(f"evidence {outcome}")
        error.answer = {"verb": "evidence", "ok": False, "outcome": outcome, "exit": 3 if outcome == "refused" else 4}
        events.evidence.side_effect = error
    monkeypatch.setattr(jj, "JjError", error_type, raising=False)
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=runs_ccjin))
    monkeypatch.setattr(jj, "history", Mock(return_value=history), raising=False)
    monkeypatch.setattr(jj, "codeteam_ccwuji", events.evidence, raising=False)
    monkeypatch.setattr(jj, "publish", events.publish)
    monkeypatch.setattr(cl, "out", Mock(return_value="RECEIPTS-TIP"))
    monkeypatch.setattr(cl, "integration_proven", Mock())
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[]))

    kwargs = {"g7_passed": True} if g7_passed else {}
    if outcome == "refused":
        with pytest.raises(SystemExit) as exc:
            cl.publish_batch(team, rec, folder, cfg, **kwargs)
        assert exc.value.code == 3
    elif outcome == "busy":
        with pytest.raises(cl.codeteam_jj.JjError):
            cl.publish_batch(team, rec, folder, cfg, **kwargs)
    else:
        cl.publish_batch(team, rec, folder, cfg, **kwargs)

    expected = []
    if history == "ccwuji" and runs_ccjin and g7_passed:
        expected.append(call.evidence(["evidence", "add", "ccjin-proven", "RECEIPTS-TIP"], team.repo, config=cfg))
        cl.out.assert_any_call(team.repo, "rev-parse", "refs/heads/integration")
    elif history == "ccwuji":
        assert call(team.repo, "rev-parse", "refs/heads/integration") not in cl.out.call_args_list
    if outcome:
        events.publish.assert_not_called()
    else:
        expected.append(call.publish(folder, "main", "integration", "BASE", config=cfg))
    assert events.mock_calls == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
