# codechi:test zit
"""Patrol's session evidence, on a real ledger and on the in-memory implementation."""

from types import SimpleNamespace

import pytest

from dan.adapters.patrol import SessionLedger
from dan.model.patrol import BranchLeftovers, LaneStates


@pytest.mark.parametrize(
    "result, held",
    [
        pytest.param((["local"], ["remote"], ["unmirrored"], 1, 2, 3, [], []), [], id="eight-elements"),
        pytest.param((["local"], ["remote"], ["unmirrored"], 1, 2, 3, [], [], ["refs/backup/wo/a"]),
                     ["refs/backup/wo/a"], id="nine-elements"),
    ],
)
def test_branch_leftovers_held(result, held):
    runtime = SimpleNamespace(branch_leftovers=lambda team, snapshot: result)
    assert SessionLedger(runtime).branch_leftovers("team", "snapshot") == BranchLeftovers(
        ["local"], ["remote"], ["unmirrored"], held
    )


def test_lane_evidence(evidence):
    """The first adapter case imports the runtime Session and builds its lane, work-order and transcript records."""
    ledger, team, tree, _ = evidence
    runtime = SimpleNamespace(t=team, ports=SimpleNamespace(seats=SimpleNamespace(session=team)))
    assert (ledger.patrol_team(runtime).root, ledger.patrol_team(runtime).repo, ledger.patrol_team(runtime).m) == (
        team.root, team.repo, team.m)
    assert ledger.patrol_team(runtime).backup_prefix == "refs/backup/"
    assert ledger.patrol_team(runtime).integration_branch == "integration"
    assert ledger.ledger_dir(team, "z", {}) == team.root / "workcrews/z"
    assert ledger.lane_states(team, "z", {}, 1000, "") == LaneStates([["q", "queued", "-"]], [], [], 0, ["q"], {})
    assert ledger.has_rows(team, "z", {}, 1000, "")
    assert not ledger.has_rows(team, "empty", {}, 1000, "")
    assert ledger.awaited(team, "z") == {"build"}
    assert ledger.lead_paths(team, "z", ["q", "missing"]) == [tree]
    assert ledger.landing_holds(team, tree)
    assert not ledger.landing_holds(team, tree.parent / "free")
    assert ledger.last_activity(tree) == 100
    assert ledger.branch_leftovers(team, {"lanes": {}}) == BranchLeftovers(["feature"], [], [])


def test_lane_states_follow_transcript(evidence):
    ledger, team, _, _ = evidence
    first, second = str(team.root / "first.jsonl"), str(team.root / "second.jsonl")
    rows = [["repair", "working", "agent-42"], ["later", "queued", "-"], ["hold", "waits for review", "agent-42"]]
    stamp = "1970-01-01T00:01:00Z"
    ended = {"repair": [("42", "dead", f"interrupted by the user; last entry user text at {stamp}", stamp)]}
    quiet = {"repair": [("42", "quiet", "no entry yet", "")]}
    missing = {"repair": [("42", "not found", "", "")]}
    assert ledger.lane_states(team, "other", {}, 1000, first) == LaneStates(rows, [], ["repair"], 0, ["later"], ended)
    assert ledger.lane_states(team, "other", {}, 1000, second) == LaneStates(rows, ["repair"], [], 0, ["later"], quiet)
    assert ledger.lane_states(team, "other", {}, 1000, "") == LaneStates(rows, ["repair"], [], 0, ["later"], missing)
    assert ledger.lane_states(team, "other", {}, 86460, first) == LaneStates(rows, [], [], 1, ["later"], ended)


def test_occupancy_is_sampled_once_each_round(evidence):
    ledger, _, tree, enter = evidence
    ledger.begin_round()
    assert not ledger.someone_inside(tree)
    enter(tree / "src")
    assert not ledger.someone_inside(tree)
    ledger.begin_round()
    assert ledger.someone_inside(tree)
    assert not ledger.someone_inside(tree.with_name("q2"))


def test_lead_tree_search_order(evidence):
    ledger, team, tree, _ = evidence
    assert ledger.lead_paths(team, "z", ["choice", "id", "store", str(tree), "missing"]) == [
        team.lane_dir("z") / "requests/agent-choice", tree.parent / "agent-id",
        team.repo / ".claude/worktrees/agent-store", tree]
