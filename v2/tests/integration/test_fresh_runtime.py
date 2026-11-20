"""Clear, first-prompt boundaries, and transcript following."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codeteam2.scheduler import Runtime
from codeteam2.transport import Refused
from test_v2 import FakeHerdr, FakeStore, FakeTeam

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only")


@pytest.fixture
def runtime(tmp_path):
    team = FakeTeam(tmp_path, ["a"])
    store = FakeStore()
    herdr = FakeHerdr({"a": "idle"})
    rt = Runtime(team, log=lambda *_: None, herdr=herdr, store=store)
    rt.workspace = lambda create=True: "w1"
    rt.ensure_lane_rendered = lambda s: None
    rt.transport = SimpleNamespace(deliver=Mock())
    return rt, team, store


def add(store, text, fresh=False):
    mid = store.add("general", "codeteam", "REQUEST", "a", "a", text)
    store.rows[mid]["fresh"] = int(fresh)
    return mid


def test_clear_types_command_and_keeps_message_queued(runtime):
    rt, team, store = runtime
    mid = add(store, "marked", True)
    rt.screen_hold = lambda *a, **k: False
    st = {}
    rt.clear(team.sessions()[0], mid, st)
    rt.transport.deliver.assert_called_once_with("a", "/clear")
    assert st["a"]["cleared_for"] == mid
    assert st["a"]["cleared_at"] > 0
    assert not st["a"].get("awaiting_turn")
    assert store.get(mid)["state"] == "queued"


def test_refused_clear_leaves_message_and_clear_record_untouched(runtime):
    rt, team, store = runtime
    mid = add(store, "marked", True)
    rt.screen_hold = lambda *a, **k: False
    rt.transport.deliver.side_effect = Refused("blocked")
    st = {}
    rt.clear(team.sessions()[0], mid, st)
    assert st.get("a", {}).get("cleared_for") is None
    assert store.get(mid)["state"] == "queued"


def test_screen_hold_prevents_clear(runtime):
    rt, team, store = runtime
    mid = add(store, "marked", True)
    rt.screen_hold = lambda *a, **k: True
    st = {}
    rt.clear(team.sessions()[0], mid, st)
    rt.transport.deliver.assert_not_called()
    assert st.get("a", {}).get("cleared_for") is None
    assert store.get(mid)["state"] == "queued"


def test_start_with_fresh_head_sends_it_alone(runtime):
    rt, team, store = runtime
    add(store, "marked", True)
    add(store, "later")
    rt.start(team.sessions()[0], {})
    assert "marked" in team.launched[1]
    assert "later" not in team.launched[1]
    assert store.get(2)["state"] == "queued"


def test_start_stops_before_fresh_after_plain_mail(runtime):
    rt, team, store = runtime
    add(store, "before")
    add(store, "marked", True)
    add(store, "after")
    rt.start(team.sessions()[0], {})
    assert "before" in team.launched[1]
    assert "marked" not in team.launched[1]
    assert "after" not in team.launched[1]
    assert store.get(2)["state"] == "queued"


@pytest.mark.parametrize("resume", [False, True])
def test_start_resets_previous_clear(runtime, resume):
    rt, team, _ = runtime
    st = {"a": {"sid": "old", "cleared_for": 5, "cleared_at": 100}}
    rt.start(team.sessions()[0], st, resume=resume)
    assert st["a"]["cleared_for"] is None
    assert st["a"]["cleared_at"] is None


def test_transcript_waits_for_new_file_then_follows_matching_header(runtime, tmp_path):
    rt, _, store = runtime
    mid = add(store, "marked", True)
    old = tmp_path / "old.jsonl"
    old.write_text('{"type":"user","message":{"content":"old"}}\n')
    rec = {"sid": "old", "transcript": str(old), "cleared_for": mid, "cleared_at": 2000000000}
    assert rt.transcript(rec) is None
    new = tmp_path / "new.jsonl"
    new.write_text(json.dumps({"type": "user", "message": {"content": "[codeteam] #1 REQUEST from codeteam to a:\nmarked"}}) + "\n")
    os.utime(new, (2000000001, 2000000001))
    assert rt.transcript(rec) == str(new)
    assert rec["sid"] == "new"
    assert rec["transcript"] == str(new)
    assert rec.get("cleared_at") is None


def _resume_sid(rt, team, st):
    seen = []
    team.write_launch_script = lambda s, resume_sid=None, mail=None: (seen.append(resume_sid), (team.dir / "l.sh", "x"))[1]
    rt.start(team.sessions()[0], st, resume=True)
    return seen[0]


def _old_transcript(tmp_path):
    old = tmp_path / "old.jsonl"
    old.write_text('{"type":"user","message":{"content":"old"}}\n')
    os.utime(old, (1000, 1000))
    return str(old)


def test_resume_applies_pending_follow_before_choosing_sid(runtime, tmp_path):
    rt, team, store = runtime
    mid = add(store, "marked", True)
    new = tmp_path / "new.jsonl"
    new.write_text(json.dumps({"type": "user", "message": {"content": "[codeteam] #1 REQUEST from codeteam to a:\nmarked"}}) + "\n")
    os.utime(new, (2000000001, 2000000001))
    st = {"a": {"sid": "old", "transcript": _old_transcript(tmp_path), "cleared_for": mid, "cleared_at": 2000000000}}
    assert _resume_sid(rt, team, st) == "new"


def test_resume_keeps_its_sid_while_follow_is_unfound(runtime, tmp_path):
    rt, team, store = runtime
    mid = add(store, "marked", True)
    st = {"a": {"sid": "old", "transcript": _old_transcript(tmp_path), "cleared_for": mid, "cleared_at": 2000000000}}
    assert _resume_sid(rt, team, st) == "old"


def test_follow_keeps_the_known_file_when_claude_code_kept_it(runtime, tmp_path):
    rt, _, store = runtime
    mid = add(store, "marked", True)
    known = tmp_path / "old.jsonl"
    known.write_text('{"type":"user","message":{"content":"old"}}\n'
                     + json.dumps({"type": "user", "message": {"content": "[codeteam] #1 REQUEST from codeteam to a:\nmarked"}}) + "\n")
    os.utime(known, (2000000001, 2000000001))
    rec = {"sid": "old", "transcript": str(known), "cleared_for": mid, "cleared_at": 2000000000}
    assert rt.transcript(rec) == str(known)
    assert rec["sid"] == "old"
    assert rec["cleared_at"] is None


def _first_prompt(rt, team, resume):
    team.launched = None
    team.write_launch_script = lambda s, resume_sid=None, mail=None: (setattr(team, "launched", (s.key, mail)),
                                                                      (team.dir / "l.sh", "x"))[1]
    rt.start(team.sessions()[0], {}, resume=resume)
    return team.launched[1]


def test_start_carries_real_mail_and_its_ride_alongs_up_to_fresh(runtime):
    rt, team, store = runtime
    store.add("general", "codeteam", "NOTE", "a", "a", "riding", ride=True)
    add(store, "before")
    add(store, "marked", True)
    mail = _first_prompt(rt, team, resume=False)
    assert "riding" in mail and "before" in mail and "marked" not in mail
    assert store.get(3)["state"] == "queued"


def test_new_start_with_only_ride_alongs_before_fresh_carries_fresh_alone(runtime):
    rt, team, store = runtime
    store.add("general", "codeteam", "NOTE", "a", "a", "riding", ride=True)
    add(store, "marked", True)
    add(store, "after")
    mail = _first_prompt(rt, team, resume=False)
    assert "marked" in mail and "riding" not in mail and "after" not in mail
    assert (store.get(1)["state"], store.get(3)["state"]) == ("queued", "queued")


@pytest.mark.parametrize("ride_first", [False, True])
def test_resumed_start_never_carries_fresh(runtime, ride_first):
    rt, team, store = runtime
    if ride_first:
        store.add("general", "codeteam", "NOTE", "a", "a", "riding", ride=True)
    mid = add(store, "marked", True)
    assert _first_prompt(rt, team, resume=True) is None
    assert store.get(mid)["state"] == "queued"


def _clear_then_drop(rt, team, store, tmp_path):
    mid = add(store, "marked", True)
    old = _old_transcript(tmp_path)
    rt.screen_hold = lambda *a, **k: False
    st = {"a": {"sid": "old", "transcript": old}}
    rt.clear(team.sessions()[0], mid, st)
    store.rows[mid]["state"] = "dropped"
    return st["a"], old


def test_follow_after_dropped_fresh_takes_file_with_clear_record(runtime, tmp_path):
    import datetime as dt
    rt, team, store = runtime
    rec, _ = _clear_then_drop(rt, team, store, tmp_path)
    at = dt.datetime.fromtimestamp(rec["cleared_at"], dt.timezone.utc).isoformat().replace("+00:00", "Z")
    new = tmp_path / "new.jsonl"
    new.write_text(json.dumps({"type": "user", "timestamp": at,
                               "message": {"content": "<command-name>/clear</command-name>\n"
                                                      "<command-message>clear</command-message>"}}) + "\n")
    os.utime(new, (rec["cleared_at"] + 1, rec["cleared_at"] + 1))
    assert rt.transcript(rec) == str(new)
    assert (rec["sid"], rec["cleared_at"]) == ("new", None)


def test_follow_after_dropped_fresh_ends_after_grace_and_uses_sid(runtime, tmp_path, monkeypatch):
    from codeteam2 import scheduler
    rt, team, store = runtime
    rec, old = _clear_then_drop(rt, team, store, tmp_path)
    assert rt.transcript(rec) is None
    monkeypatch.setattr(scheduler, "ts", lambda: rec["cleared_at"] + 121)
    assert rt.transcript(rec) == old
    assert (rec["cleared_for"], rec["cleared_at"]) == (None, None)


def test_follow_for_held_fresh_does_not_end_after_grace(runtime, tmp_path, monkeypatch):
    from codeteam2 import scheduler
    rt, team, store = runtime
    rec, _ = _clear_then_drop(rt, team, store, tmp_path)
    store.rows[rec["cleared_for"]]["state"] = "held"
    monkeypatch.setattr(scheduler, "ts", lambda: rec["cleared_at"] + 121)
    assert rt.transcript(rec) is None
    assert rec["cleared_at"] is not None
