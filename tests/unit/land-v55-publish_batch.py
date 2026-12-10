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
    jj = SimpleNamespace(publish=Mock(return_value="TARGET"), PublishRefused=PublishRefused)
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "reset_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "mark_published_moves", Mock(), raising=False)
    monkeypatch.setattr(cl, "move_live_checkout", Mock())
    # Where G8 holds the approvals lock is land-v55-g8-window.py's; /team is no folder to lock in.
    monkeypatch.setattr(cl, "approvals_lock", lambda _team: nullcontext())
    events = []
    monkeypatch.setattr(cl, "mark_approval_published", Mock(side_effect=lambda team, zone, commit: events.append(("published", zone, commit))))
    monkeypatch.setattr(cl, "save_record", Mock(side_effect=lambda path, rec: events.append(("save", path, rec.copy()))))
    monkeypatch.setattr(cl, "publish_landing", Mock(side_effect=lambda team, change, rec, folder, step, recheck=True: events.append(("publish", change, rec.copy()))))
    return team, rec, jj, events


def test_moves_base_once_then_saves_and_publishes_each_member_in_order(setup):
    team, rec, jj, events = setup
    cl.publish_batch(team, rec, Path("/integration"))
    jj.publish.assert_called_once_with(Path("/integration"), "main", "integration", "BASE")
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
        cl.publish_batch(team, rec, Path("/integration"))
    assert exc.value.args == (
        "publish refused: moved; integration reset to MOVED; once the orchestrator accepts the moved "
        "main (accept-positions), land the batch again from G6: land-change --all", cl.GATE,
    )
    cl.reset_batch.assert_called_once_with(team, rec, Path("/integration"), origin="MOVED", step="land-verdict")
    assert events == []


def test_member_exit_is_saved_until_remaining_members_publish(setup):
    team, rec, jj, events = setup
    def publish(team, change, rec, folder, step, recheck=True):
        events.append(change)
        if change == "A":
            raise SystemExit(1)
    cl.publish_landing.side_effect = publish
    with pytest.raises(SystemExit) as exc:
        cl.publish_batch(team, rec, Path("/integration"))
    assert exc.value.code == 1
    assert [event for event in events if isinstance(event, str)] == ["A", "B"]


@pytest.mark.parametrize("runs_ccjin,outcome,g7_passed,comments_only,name,no_build,no_new_failure", [
    (True, None, True, False, "ccjin-proven", False, False),
    (True, "refused", True, False, "ccjin-proven", False, False),
    (True, "busy", True, False, "ccjin-proven", False, False),
    (False, None, False, False, None, False, False),
    (True, None, False, False, None, False, False),
    (False, None, True, False, "g7-passed", False, False),
    (False, "refused", True, False, "g7-passed", False, False),
    (False, "busy", True, False, "g7-passed", False, False),
    (False, None, False, True, "comments-only", False, False),
    (True, None, False, True, "comments-only", False, False),
    (False, "refused", False, True, "comments-only", False, False),
    (True, "refused", False, True, "comments-only", False, False),
    (True, None, True, False, "comments-only", True, False),
    (False, None, True, False, "comments-only", True, False),
    (True, None, False, False, "g7-no-new-failure", False, True),
    (False, "refused", True, False, "g7-no-new-failure", False, True),
    (True, None, False, True, "comments-only", False, True),
    (False, None, False, False, "comments-only", True, True),
], ids=["ccwuji", "ccwuji-refused", "ccwuji-busy", "ccwuji-no-ccjin", "ccwuji-no-g7-pass",
        "g7-passed", "g7-passed-refused", "g7-passed-busy", "comments-no-ccjin", "comments-ccjin",
        "comments-no-ccjin-refused", "comments-ccjin-refused", "retried-comments-ccjin", "retried-comments-no-ccjin",
        "no-new-failure", "no-new-failure-over-g7-passed-refused", "no-new-failure-comments", "no-new-failure-no-build"])
def test_publish_batch_evidence(setup, monkeypatch, runs_ccjin, outcome, g7_passed, comments_only, name, no_build,
                                no_new_failure):
    team, rec, jj, _ = setup
    team.repo = Path("/repo")
    folder = Path("/integration")
    events = Mock()
    events.publish.return_value = "TARGET"
    error_type = type("JjError", (Exception,), {})
    if outcome:
        error = error_type(f"evidence {outcome}")
        error.answer = {"verb": "evidence", "ok": False, "outcome": outcome, "exit": 3 if outcome == "refused" else 4}
        events.evidence.side_effect = error
    monkeypatch.setattr(jj, "JjError", error_type, raising=False)
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=runs_ccjin))
    monkeypatch.setattr(jj, "codeteam_ccwuji", events.evidence, raising=False)
    monkeypatch.setattr(jj, "publish", events.publish)
    monkeypatch.setattr(cl, "out", Mock(return_value="RECEIPTS-TIP"))
    monkeypatch.setattr(cl, "integration_proven", Mock())
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[]))

    if no_build:
        for member in rec["batch"]:
            member["no_build"] = "comment-only: no build, no tests"
    kwargs = {"g7_passed": True} if g7_passed else {}
    if comments_only:
        kwargs["comments_only"] = True
    if no_new_failure:
        kwargs["no_new_failure"] = True
    if outcome == "refused":
        with pytest.raises(SystemExit) as exc:
            cl.publish_batch(team, rec, folder, **kwargs)
        assert exc.value.code == 3
    elif outcome == "busy":
        with pytest.raises(cl.codeteam_jj.JjError):
            cl.publish_batch(team, rec, folder, **kwargs)
    else:
        cl.publish_batch(team, rec, folder, **kwargs)

    expected = []
    if name:
        expected.append(call.evidence(["evidence", "add", name, "RECEIPTS-TIP"], team.repo))
    else:
        assert call(team.repo, "rev-parse", "refs/heads/integration") not in cl.out.call_args_list
    if outcome:
        events.publish.assert_not_called()
    else:
        expected.append(call.publish(folder, "main", "integration", "BASE"))
    assert events.mock_calls == expected
    if name:
        assert call(team.repo, "rev-parse", "refs/heads/integration") in cl.out.call_args_list



def test_member_sent_back_after_landing_leaves_and_rest_lands_again(setup, monkeypatch, capsys):
    team, rec, jj, events = setup
    team.notify = Mock()
    single = {"change_id": "B", "zone": "lib", "base": "BASE"}
    monkeypatch.setattr(cl, "integration_proven", Mock())
    monkeypatch.setattr(cl, "record_publish_evidence", Mock())
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[rec["batch"][0]]))
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "coord-" + zone)
    monkeypatch.setattr(cl, "land_batch", Mock(return_value=(Path("/integration"), single)), raising=False)
    monkeypatch.setattr(cl, "wait_for_verdict", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_landing", Mock())
    cl.reset_batch.return_value = "BASE"
    cl.publish_batch(team, rec, Path("/integration"), "land-change")
    assert "not published A: integration back on BASE; back to zone/app" in capsys.readouterr().out
    cl.land_batch.assert_called_once_with(team, ["B"], zones={"B": "lib"})
    jj.publish.assert_not_called()
    # A second G7 on the new tip (SPEC v5.5 §8 step 4, §11): the rest waits for it under the caller's step.
    cl.wait_for_verdict.assert_called_once_with(team, "B", single, Path("/integration"), "land-change")
    cl.publish_landing.assert_not_called()

def test_publish_batch_sent_back_set_leaves_together(setup, monkeypatch, capsys):
    team, rec, jj, _ = setup
    team.notify = Mock()
    rec["batch"][0]["v55_set"] = "bundle"
    rec["batch"][1]["v55_set"] = "bundle"
    rec["batch"] += [{"change_id": "C", "zone": "web", "commit": "CC"},
                     {"change_id": "D", "zone": "ops", "commit": "CD", "v55_set": "other"}]
    monkeypatch.setattr(cl, "integration_proven", Mock())
    monkeypatch.setattr(cl, "record_publish_evidence", Mock())
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[rec["batch"][0]]))
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "coord-" + zone)
    monkeypatch.setattr(cl, "reland_rest", Mock(return_value=True))
    cl.reset_batch.return_value = "BASE"

    cl.publish_batch(team, rec, Path("/integration"), "land-change")

    output = capsys.readouterr().out
    assert "not published A" in output and "not published B" in output
    partner = [args for args in team.notify.call_args_list if args.args[0] == "coord-lib"]
    assert len(partner) == 1 and "bundle" in partner[0].args[2] and "A" in partner[0].args[2]
    assert cl.reland_rest.call_args.args[1] == rec["batch"][2:]
    jj.publish.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
