# codechi:test zit
from functools import partial
"""Choose the landed history held by each work order and recheck only new overlaps."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.review import conflicts, history, merge
from dan.testing.landing_review import review_case


@pytest.mark.parametrize("latest", ["integration", "landing", "archive"])
def test_newest_shared_base_includes_archived_landing(shared_files, monkeypatch, latest):
    team, ports = review_case(shared_files)
    ports.merged_base = Mock(return_value=None)
    archive = "refs/archive/landing-before-rewrite"
    refs = {"refs/heads/landing": "landing", "refs/heads/integration": "integration", archive: "archive"}

    def git(p, repo, command, *args, check):
        assert p is ports and repo == team.repo and not check
        if command == "for-each-ref":
            assert args == ("--format=%(refname)", "refs/archive/landing*")
            return SimpleNamespace(stdout=archive, returncode=0)
        assert command == "merge-base"
        if args[0] == "--is-ancestor":
            return SimpleNamespace(returncode=int(args[2] != latest))
        return SimpleNamespace(stdout=refs[args[1]], returncode=0)

    monkeypatch.setattr(history, "git", git)
    assert history.own_base(team, team.repo, ports=ports) == latest
    assert ports.merged_base.call_args.args[2] == list(refs)


@pytest.mark.parametrize("held_by", ["base", "first", "second", None])
def test_recheck_excludes_history_held_by_any_set_member(shared_files, monkeypatch, held_by):
    team, ports = review_case(shared_files)
    team.zones = {"A": ["A"]}
    entry = dict(wo="w", base="base", tips=[["w", "first"], ["partner", "second"]], zones=["A"])
    shared_files.write_text(team.dir / "landed.log", json.dumps(dict(hash="prior", range="start..prior", wos=["x"])))
    ports.merged_landing = Mock(side_effect=lambda git, commit, held: held_by in held)
    monkeypatch.setattr(conflicts, "git", Mock(return_value=SimpleNamespace(returncode=0)))
    monkeypatch.setattr(conflicts, "out", Mock(return_value="A/x"))
    monkeypatch.setattr(merge, "out", Mock(return_value="A/work"))
    assert merge.landing_recheck(team, entry, "old", "tip", ports=ports) == (held_by is None)
    assert ports.merged_landing.call_args.args[1:] == ("prior", ("base", "first", "second"))
    journal = team.dir / "recheck.jsonl"
    if held_by is None:
        row = json.loads(shared_files.read_text(journal))
        assert row["overlapping"] == ["x"] and row["files"] == ["A/work"] and row["set"] == ["w", "partner"]
    else:
        assert not shared_files.exists(journal)
    assert conflicts.conflicting_landings(team, "base", "old", ["A/x"], ["first", "second"], ports=ports) == (
        ["x"] if held_by is None else [])


@pytest.mark.parametrize("merged,expected", [("automatic", True), ("edited", False)])
def test_hand_edits_to_a_merge_stay_in_review(shared_files, monkeypatch, merged, expected):
    team, ports = review_case(shared_files)
    monkeypatch.setattr(history, "out", Mock(side_effect=["tip first second", merged]))
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout="automatic\n"))
    monkeypatch.setattr(history, "git", git)
    assert history._clean_auto_merge(team, "tip", ports=ports) is expected
    git.assert_called_once_with(ports, team.repo, "merge-tree", "--write-tree", "first", "second", check=False)


@pytest.mark.parametrize("moved", [True, False])
def test_queued_order_only_suggests_cancel_for_moved_branch(shared_files, moved, capsys):
    from dan.landing.queue.members import _refuse_unlandable_set

    team, ports = review_case(shared_files)
    ports.lane_branch_head = Mock()
    ports.lane_entry_moved = Mock(return_value=[("w", "a" * 40, "1" * 40)] if moved else [])
    ports.save_record(team.dir / "queue/one.json", dict(wo="w", wos=["w"], tip="1" * 40))
    with pytest.raises(SystemExit) as refusal:
        _refuse_unlandable_set(team, ["first", "w"], ports=ports)
    text = capsys.readouterr().err
    assert refusal.value.code == 5 and "w is already queued" in text
    assert ("1111111111 -> aaaaaaaaaa" in text) == moved
    assert ("land-cancel w, then land w" in text) == moved


def test_moved_tip_refuses_before_merging_and_keeps_entry(shared_files):
    from dan.integration.lane_entry_refused import lane_entry_refused

    team, ports = review_case(shared_files)
    ports.lane_entry_refused = partial(lane_entry_refused, ports=ports)
    ports.lane_branch_head = Mock()
    ports.lane_hold_moved = Mock(return_value=True)
    path = team.dir / "queue/set.json"
    entry = dict(wo="a", wos=["a", "b"], tip="first", tips=[["a", "first"], ["b", "second"]],
                 base="base", zones=["A", "B"], review="land")
    ports.save_record(path, entry)
    assert merge.land_entry(team, path, ports=ports) == 5
    assert ports.lane_hold_moved.call_args.args[:4] == (team, path, entry, [("a", "first"), ("b", "second")])
    assert shared_files.exists(path) and not ports.proc.processes


def test_wrong_feature_names_only_pending_other_reviews(shared_files, capsys):
    from dan.landing.review.filing import cmd_finding

    team, ports = review_case(shared_files)
    ports.session = "Kong"
    for wo, feature, state in [("w1", "G", "pending"), ("w2", "H", "pending"), ("w3", "I", "land")]:
        ports.save_record(team.dir / f"reviews/{wo}.json", dict(stage=3, wo=wo, feature=feature, state=state,
                                                               reviewers={"Kong": "pending"}))
    with pytest.raises(SystemExit) as refusal:
        cmd_finding(team, SimpleNamespace(feature="F", wo=["w1", "w2", "w3"]), ports=ports)
    text = capsys.readouterr().err
    assert refusal.value.code == 5 and "feature F has no work orders under review" in text
    assert "w1 is under review in feature G" in text and "w2 is under review in feature H" in text
    assert "w3 is under review" not in text


@pytest.mark.parametrize("partners,first,other,merges,clean,expected", [
    ([], [], [], [], False, ["a", "b", "side"]),
    (["partner"], ["a", "m"], ["b"], ["m"], True, ["a", "side"]),
    (["partner"], ["a", "m"], ["b"], ["m"], False, ["a", "side", "m"]),
    (["partner"], ["a", "b"], ["b"], [], False, ["a", "b", "side"]),
    (["partner"], ["a", "m"], ["b", "m"], ["m"], False, ["a", "side", "m"]),
    (["partner"], ["a"], ["b", "m"], ["m"], False, ["a", "side"]),
], ids=["lone", "partner", "hand-edit", "fast-forward", "shared-edit", "partner-edit"])
def test_merge_ownership_keeps_side_work_and_shared_edits(shared_files, monkeypatch, partners, first, other,
                                                          merges, clean, expected):
    team, ports = review_case(shared_files)
    chains = {"tip": first, "partner": other}
    monkeypatch.setattr(history, "_first_parent_commits", lambda t, tip, *, ports: set(chains[tip]))
    monkeypatch.setattr(history, "_clean_auto_merge", Mock(return_value=clean))
    monkeypatch.setattr(history, "landed_refs", Mock(return_value=["landing"]))
    monkeypatch.setattr(history, "out", Mock(side_effect=["\n".join(merges), "changed"]))
    review = Mock(return_value=["a", "b", "side"])
    monkeypatch.setattr(history, "review_range", review)
    assert history.own_commits(team, "tip", partners, ["seen"], ports=ports) == expected
    review.assert_called_once_with(team, "tip", ["seen"], ports=ports)


@pytest.mark.parametrize("grouped", [True, False])
def test_reviewer_command_distinguishes_member_and_whole_set(shared_files, monkeypatch, grouped):
    from dan.landing.review import requests

    team, ports = review_case(shared_files)
    monkeypatch.setattr(requests, "landed_refs", Mock(return_value=["landing", "integration"]))
    row = dict(wo="a", zone="A", feature="feat", tip="tip", recipient="Kong",
               seen={"Kong": ["seen"]}, commits={"Kong": ["own", "edit"]})
    if grouped:
        row["with"] = [dict(wo="b", zone="B", tip="partner")]
    text = requests.stage3_request(team, [row], ports=ports)
    if grouped:
        assert f"git -C {team.repo} show --cc own edit;" in text
        assert "log --no-merges -p tip partner --not landing integration" in text
    else:
        assert "log --no-merges -p tip --not landing integration seen;" in text
