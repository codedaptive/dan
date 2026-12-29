# codechi:test zit
"""Data contracts shared across loaders and program boundaries."""
import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from dan.model.errors import Denied, HerdrError, JjError, LockStall, PublishRefused, Refused
from dan.model.history import (SQUASH_COMMIT_PREFIX, SQUASH_PREFIX, ZIT_LOCK_PREFIX, JoinResult, Landing,
                               MergeCheck, Refusal, Squash, ZoneMove)
from dan.model.patrol import LEAD_IN, ROUTING, TEXT
from dan.model.queue import Config
from dan.model.records import Finding, QueueEntry, Receipt, Request, Scan, TranscriptRecord
from dan.model.scheduler import READY, START_GRACE_S
from dan.model.team import Session, Team, Zone


@pytest.mark.parametrize("token, after, before", [
    ("HELD ON PURPOSE", "act on each line.", "IDLE WITH WORK"),
    ("REBASED", "SERIAL:", "OLD LEAD"),
    ("OLD LEAD", "REBASED", "LANDING REFUSED"),
    ("LANDING REFUSED", "OLD LEAD", "BRANCHES:"),
    ("accept-positions", "LANDING REFUSED", "BRANCHES:"),
])
def test_patrol_text_flags(token, after, before):
    assert all(value in TEXT for value in (token, after, before))
    assert TEXT.index(after) < TEXT.index(token) < TEXT.index(before)


def test_patrol_text_parts():
    assert LEAD_IN == "PATROL (codeteam, riding along): "
    assert TEXT == LEAD_IN + ROUTING
    assert not ROUTING.startswith(LEAD_IN)
    assert ROUTING.startswith("act on each line.")


def test_record_shapes():
    rows = [Team(lanes=[Zone(name="api")]), Request(wo="one", tree="/tree", zone="api"),
            Receipt(tests={"list": "123"}), Finding(kind="security"), QueueEntry(review="land"),
            TranscriptRecord(type="user")]
    assert all(type(row) is dict for row in rows)
    assert json.loads(json.dumps(rows)) == rows


@pytest.mark.parametrize("kwargs,expected", [({}, "claude"), ({"harness": "codex"}, "codex")])
def test_seat(kwargs, expected):
    seat = Session("api", "Lead-api", "lane", "api", Path("repo"), **kwargs)
    assert (seat.key, seat.display, seat.kind, seat.agent, seat.cwd, seat.harness) == (
        "api", "Lead-api", "lane", "api", Path("repo"), expected)


def test_independent_scans():
    scan = Scan()
    scan.finished.add("id")
    assert Scan().finished == set()


def test_state_names():
    assert (ZIT_LOCK_PREFIX, SQUASH_PREFIX, SQUASH_COMMIT_PREFIX) == (
        "codeteam-zit-", "codeteam-squash-", "codeteam-commit-")
    assert not SQUASH_COMMIT_PREFIX.startswith(SQUASH_PREFIX)


def test_scheduler_values():
    assert READY == ("idle", "done")
    assert START_GRACE_S == 120


def test_result_dataclasses_are_frozen_and_equal():
    result = JoinResult("conflicted", {"aaa111": ("a.py",)})
    assert result == JoinResult(status="conflicted", conflicts={"aaa111": ("a.py",)})
    assert Squash("change", "commit", True) == Squash(change_id="change", commit_id="commit", conflicted=True)
    assert MergeCheck(False, ("a.py",)) == MergeCheck(clean=False, paths=("a.py",))
    for frozen, field, value in ((result, "status", "joined"), (Squash("change", "commit", False), "conflicted", True),
                                 (MergeCheck(True, ()), "clean", False)):
        with pytest.raises(FrozenInstanceError):
            setattr(frozen, field, value)


def test_history_results():
    joined = JoinResult("joined", {})
    landed = Landing(True, "commit", (), ())
    assert joined.warning is None and landed.settled == ()
    for result, field in [(landed, "landed"), (ZoneMove("later", {}, None, None, None), "status")]:
        with pytest.raises(FrozenInstanceError):
            setattr(result, field, None)


def test_history_refusal():
    error = JjError("refused")
    error.answer = {"outcome": "zone-paused"}
    assert error.answer["outcome"] == Refusal.ZONE_PAUSED
    refused = PublishRefused("main", "old", "new")
    assert isinstance(refused, JjError) and refused.answer is None
    assert (refused.base, refused.expected, refused.position) == ("main", "old", "new")
    assert str(refused) == "base main is at new, not old; nothing moved"


def test_session_errors():
    error = HerdrError("busy", "working")
    assert str(error) == "busy: working"
    assert Refused(error.code).code == "busy"
    assert Denied("outside", ("path", "write")).ask == ("path", "write")


def test_queue_settings():
    assert Config(8, 0.9, 24, 1, {}).land_jobs == 6


def test_stalled_ticket():
    timeout = LockStall("one", 5)
    assert timeout.ticket == "one"
    assert str(timeout) == "gave up waiting 5 s for Q/.lock to write job one"
    failure = LockStall("two", 5, OSError("busy"))
    assert failure.ticket == "two"
    assert str(failure) == "could not take Q/.lock to write job two: busy"
