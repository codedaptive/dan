# codechi:test zit
import sys
import contextlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.integration.land_one import land_one
from dan.integration.moved_line import moved_line


@pytest.fixture
def queued(tmp_path, shared_files):
    path = tmp_path / "entry.json"
    entry = {"wo": "first", "wos": ["first", "second"], "tip": "a",
             "tips": [["first", "a"], ["second", "b"]],
             "integration": "owed", "review": "land"}
    shared_files.write_text(path, json.dumps(entry))
    state = {"locked": False, "events": []}
    team = SimpleNamespace(wo_file=lambda wo: tmp_path / f"{wo}.json")

    @contextlib.contextmanager
    def lock(team_):
        assert team_ is team
        assert not state["locked"]
        state["locked"] = True
        try:
            yield
        finally:
            state["locked"] = False

    def prune(team_):
        assert team_ is team and state["locked"]
        state["events"].append("prune")

    def lookup(team_, wo):
        assert team_ is team and state["locked"]
        state["events"].append("lookup")
        return path if wo in entry["wos"] and shared_files.exists(path) else None

    def die(message):
        raise SystemExit(message)

    def members(value):
        return [(wo, tip) for wo, tip in value["tips"]]

    land = SimpleNamespace(files=shared_files, error=lambda msg: print(msg, file=sys.stderr), Lock=lock, prune_queue=Mock(side_effect=prune),
                           entry_path=Mock(side_effect=lookup), die=Mock(side_effect=die),
                           land_entry=Mock(), queue_batch=Mock(), entry_members=members,
                           lane_entry_moved=Mock(return_value=[]), lane_branch_head=Mock(),
                           REFUSED=5, GATE=3)
    return SimpleNamespace(team=team, land=land, path=path, entry=entry, state=state)


def test_missing_entry_is_pruned_then_refused(queued):
    queued.land.files.remove(queued.path)
    with pytest.raises(SystemExit, match="first is not queued"):
        land_one(queued.team, "first", queued.land)
    assert queued.state["events"] == ["prune", "lookup"]
    queued.land.die.assert_called_once_with("first is not queued")
    queued.land.land_entry.assert_not_called()
    queued.land.queue_batch.assert_not_called()
    assert not queued.state["locked"]


def test_entry_without_integration_lands_under_lock(queued):
    del queued.entry["integration"]
    queued.land.files.write_text(queued.path, json.dumps(queued.entry))

    def legacy(team, path):
        assert queued.state["locked"]
        assert (team, path) == (queued.team, queued.path)
        queued.land.files.remove(path)
        return 3

    queued.land.land_entry.side_effect = legacy
    assert land_one(queued.team, "first", queued.land) == 3
    assert not queued.land.files.exists(queued.path)
    assert queued.state["events"] == ["prune", "lookup"]
    queued.land.queue_batch.assert_not_called()
    assert not queued.state["locked"]


MOVED = [("second", "1111111111aaaa", "2222222222bbbb")]
MOVED_TOKENS = ["second 2222222222 -> 1111111111", "land-cancel first", "land first"]


@pytest.mark.parametrize("moved, expected", [
    ([], None),
], ids=["none-moved"])
def test_moved_line(queued, moved, expected):
    queued.land.lane_entry_moved.return_value = moved
    assert moved_line(queued.team, "first", queued.entry, queued.land, "is held") == expected
    queued.land.lane_entry_moved.assert_called_once_with(
        queued.team, queued.land.entry_members(queued.entry), queued.land.lane_branch_head)


@pytest.mark.parametrize("change, moved, tokens, absent", [
    ({"review": "pending"}, [], [], None),
    ({"review": "send-back"}, [], [], None),
    ({"hold": True}, [], ["land-hold first --release", "wo-hold first --release"], None),
    ({"hold": True}, MOVED, MOVED_TOKENS, "land-hold"),
], ids=["review-pending", "review-send-back", "held", "held-and-moved"])
def test_owed_entry_refused_before_its_batch(queued, capsys, change, moved, tokens, absent):
    queued.land.files.write_text(queued.path, json.dumps(queued.entry | change))
    queued.land.lane_entry_moved.return_value = moved
    assert land_one(queued.team, "first", queued.land) == 5
    assert queued.land.files.exists(queued.path)
    queued.land.queue_batch.assert_not_called()
    queued.land.land_entry.assert_not_called()
    err = capsys.readouterr().err
    assert all(token in err for token in tokens)
    assert absent is None or absent not in err
    if moved:
        queued.land.lane_entry_moved.assert_called_once_with(
            queued.team, [("first", "a"), ("second", "b")], queued.land.lane_branch_head)


@pytest.mark.parametrize("moved, tokens", [([], []), (MOVED, MOVED_TOKENS)],
                         ids=["stays-queued", "moved-members-cancel-and-requeue"])
def test_owed_entry_still_queued_after_its_batch_is_refused(queued, capsys, moved, tokens):
    queued.land.lane_entry_moved.return_value = moved
    assert land_one(queued.team, "first", queued.land) == 5
    assert queued.land.files.exists(queued.path)
    queued.land.queue_batch.assert_called_once_with(queued.team, [queued.path], queued.land)
    err = capsys.readouterr().err
    assert all(token in err for token in tokens)


def test_owed_entry_runs_alone_outside_lock_and_all_members_landed(queued):
    other = queued.path.parent / "other.json"
    queued.land.files.write_text(other, '{"wo": "other"}')

    def batch(team, paths, land):
        assert not queued.state["locked"]
        assert team is queued.team and land is queued.land
        assert paths == [queued.path]
        queued.land.files.remove(queued.path)
        for wo in ("first", "second"):
            queued.land.files.write_text(team.wo_file(wo).with_suffix(".landed.json"), "{}")

    queued.land.queue_batch.side_effect = batch
    assert land_one(queued.team, "second", queued.land) == 0
    queued.land.queue_batch.assert_called_once_with(queued.team, [queued.path], queued.land)
    queued.land.land_entry.assert_not_called()
    assert queued.land.files.exists(other)


@pytest.mark.parametrize("vanished", [False, True], ids=["member-record-missing", "entry-vanished-during-batch"])
def test_entry_leaving_the_queue_unlanded_is_gate(queued, vanished):
    def batch(team, paths, land):
        queued.land.files.remove(queued.path)
        if vanished:
            raise FileNotFoundError(queued.path)
        queued.land.files.write_text(team.wo_file("first").with_suffix(".landed.json"), "{}")

    queued.land.queue_batch.side_effect = batch
    assert land_one(queued.team, "first", queued.land) == 3
    queued.land.queue_batch.assert_called_once_with(queued.team, [queued.path], queued.land)
