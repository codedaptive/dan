"""A helper whose session has ended, read through loop's real code (importing it loads v1, too slow for unit tests)."""

import fcntl
import json
import threading

import pytest


@pytest.mark.parametrize("reads,kind,reason,root", [
    ([(1000, "closed"), (1060, "closed")], "dead", "pane closed", "set"),
    ([(1000, "absent"), (1060, "absent")], "dead", "absent from herdr", "set"),
    ([(1000, "not-found"), (1060, "not-found")], "dead", "absent from herdr", "set"),
    ([(1000, "down"), (1060, "down")], "quiet", None, "set"),
    ([(1000, "empty"), (1060, "empty")], "quiet", None, "set"),
    ([(1000, "no-reply"), (1060, "no-reply")], "quiet", None, "set"),
    ([(1000, "closed")], "quiet", None, "set"),
    ([(1000, "absent")], "quiet", None, "set"),
    ([(1000, "absent"), (1030, "absent")], "quiet", None, "set"),
    ([(1000, "live"), (1060, "live")], "quiet", None, "set"),
    ([(1000, "closed"), (1060, "closed")], "dead", "pane closed", "default"),
    ([(1000, "closed"), (1060, "closed")], "dead", "pane closed", "unset"),
], ids=["pane-closed", "absent-from-herdr", "agent-not-found", "herdr-down", "no-other-seat", "empty-reply",
        "closed-once", "one-answered-read", "reads-30-seconds-apart", "live-session", "default-worktree-root",
        "codeteam-home-unset"])
def test_helper_state_session_ended(watch_transcript, session_team, reads, kind, reason, root):
    path = watch_transcript.build("quiet")
    module, view, _ = session_team(root)
    for view.now, view.state in reads:
        actual_kind, what, _ = module.helper_state(path)
    assert actual_kind == kind
    if reason:
        assert reason in what


@pytest.mark.parametrize("seat,kind,reason", [
    ({"sid": "newer", "earlier_sids": [{"sid": "session", "ended_at": 900}]}, "dead",
     "session ended: seat lane started since under session newer (at 1970-01-01T00:15:00+00:00)"),
], ids=["restarted-session"])
def test_helper_state_restarted_session(watch_transcript, session_team, seat, kind, reason):
    path = watch_transcript.build("quiet")
    module, view, team = session_team("set")
    (team / "v2" / "state.json").write_text(json.dumps({"lane": seat, "orc": {"sid": "other"}}))
    view.now, view.state = 1000, "closed"
    actual_kind, what, _ = module.helper_state(path)
    assert not (team / "watch-agent-absent.json").exists()
    assert actual_kind == kind
    assert what.partition("; ")[0] == reason


@pytest.mark.parametrize("seat,sid,expected", [
    ({"sid": "newer", "earlier_sids": [{"sid": "session", "ended_at": 900}]}, "nobody", None),
], ids=["unrecorded-session"])
def test_session_ended_unrecorded(session_team, seat, sid, expected):
    module, _, team = session_team("set")
    (team / "v2" / "state.json").write_text(json.dumps({"lane": seat, "orc": {"sid": "other"}}))
    assert module.session_ended(sid, 1000) == expected


@pytest.mark.parametrize("kept,then_state,then_sidecar,sidecar,ended", [
    ({}, "closed", {"other": 5}, {"other": 5, "session": 1000}, None),
    ({"session": 900}, "live", {}, {}, None),
], ids=["keeps-another-writers-change", "live-clear-before-a-stale-absent-read"])
def test_session_ended_under_the_sidecar_lock(session_team, kept, then_state, then_sidecar, sidecar, ended):
    """session_ended starts on a closed pane while another writer holds the sidecar's lock; that writer leaves herdr
    answering then_state and the sidecar then_sidecar, and session_ended judges what it finds after."""
    module, view, team = session_team("set")
    # A live read first loads loop's modules (seconds) and writes nothing, so the worker below reaches the lock at once.
    view.state = "live"
    module.session_ended("session", 990)
    path = team / "watch-agent-absent.json"
    path.write_text(json.dumps(kept))
    view.state = "closed"
    result = []
    with open(team / "watch-agent-absent.json.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        worker = threading.Thread(target=lambda: result.append(module.session_ended("session", 1000)))
        worker.start()
        worker.join(1)
        view.state = then_state
        path.write_text(json.dumps(then_sidecar))
    worker.join()
    assert json.loads(path.read_text()) == sidecar
    assert result == [ended]
