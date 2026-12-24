# codechi:test zit
from functools import partial
"""Record and branch boundaries of review, landing and recovery."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.integration.lane_entry_refused import lane_entry_refused

from dan.landing.docs_pass import promotion
from dan.landing.folders.changes import live_cwd_pid
from dan.landing.hook.attributes import guarded_refs
from dan.landing.landing import workspace
from dan.landing.queue import members
from dan.landing.review import ended, history, merge, requests
from dan.landing.review.rereview import stage3_reviewers
from dan.landing.shared.commands import REFUSED
from dan.landing.shared.records import open_records
from dan.landing.validation import findings
from dan.model.process import Result
from dan.testing.landing_review import review_case


def test_guard_deduplicates_branches_and_can_exclude_base(shared_files):
    team, _ = review_case(shared_files)
    assert guarded_refs(team) == ["refs/heads/landing", "refs/heads/integration", "refs/heads/main"]
    team.landing = team.integration
    assert guarded_refs(team) == ["refs/heads/integration", "refs/heads/main"]
    team.cfg["guard_base"] = False
    assert guarded_refs(team) == ["refs/heads/integration"]


def test_landing_compare_and_move_has_marker_and_keeps_queue_on_failure(shared_files, monkeypatch, capsys):
    team, ports = review_case(shared_files)
    git = Mock(return_value=SimpleNamespace(returncode=1, stderr="moved"))
    monkeypatch.setattr(workspace, "git", git)
    assert not workspace.move_landing(ports, team, "new", "old")
    assert capsys.readouterr() == ("", "landing did not move: moved; the entry stays queued\n")
    git.assert_called_once_with(ports, team.repo, "update-ref", "refs/heads/landing", "new", "old",
                                env={"CODETEAM_LAND_TOOL": "1"}, check=False)


@pytest.mark.parametrize("queued", [False, True])
def test_stamp_replay_only_resubmits_unqueued_commit(shared_files, monkeypatch, queued):
    team, ports = review_case(shared_files)
    ports.python, ports.here = "python", Path("/bin")
    name = "docs-stamp-C"
    team.save_wo({"wo": name, "branch": "wo/stamp"})
    monkeypatch.setattr(promotion, "entry_path", Mock(return_value=queued))
    monkeypatch.setattr(promotion, "out", Mock(return_value="stamp\n\nMade-By: codeteam-land"))
    spawn = Mock()
    monkeypatch.setattr(promotion, "spawn", spawn)
    monkeypatch.setattr(promotion, "cmd_wo_retire", Mock(side_effect=AssertionError))
    assert promotion.resume_stamp(ports, team, name) and shared_files.exists(team.wo_file(name))
    assert spawn.called == (not queued)
    if not queued:
        assert "land docs-stamp-C" in spawn.call_args.args[1]


@pytest.mark.parametrize("pending,set_aside", [(True, False), (False, True), (False, False)])
def test_unchecked_or_pending_entry_refuses_before_reading_order(shared_files, monkeypatch, pending, set_aside, capsys):
    team, ports = review_case(shared_files)
    ports.lane_entry_refused = partial(lane_entry_refused, ports=ports)
    team.wo = Mock(side_effect=AssertionError)
    path = team.dir / "queue/work.json"
    entry = dict(wo="work", wos=["work"], review="pending", tip="tip", base="base", zones=[])
    if not pending:
        del entry["tip"]
    shared_files.write_text(path, json.dumps(entry))
    aside = Mock(return_value=set_aside)
    monkeypatch.setattr(merge, "set_aside_entry", aside)
    assert merge.land_entry(team, path, ports=ports) == REFUSED
    if not pending:
        assert "a queue entry without current Stage 2/3 records" in capsys.readouterr().err
    assert aside.called == (not pending)
    assert not ports.proc.processes


def test_set_moves_once_and_queue_is_consumed_before_cleanup(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    ports.lane_entry_refused = ports.v54_orc_refusal = Mock(return_value=False)
    path = team.dir / "queue/set.json"
    shared_files.write_text(path, json.dumps({"wo": "a", "base": "base"}))
    for wo in ("a", "b"):
        team.save_wo({"wo": wo})
    monkeypatch.setattr(merge, "entry_members", Mock(return_value=[("a", "A"), ("b", "B")]))
    monkeypatch.setattr(merge, "integration_holders", Mock(return_value=[]))
    monkeypatch.setattr(merge, "out", Mock(return_value="old"))
    monkeypatch.setattr(merge, "merge_landing_member", Mock(side_effect=[("one", []), ("two", [])]))
    move = Mock(return_value=True)
    monkeypatch.setattr(merge, "move_landing", move)
    monkeypatch.setattr(merge, "landing_recheck", Mock(return_value=True))
    record = Mock(return_value=[])
    monkeypatch.setattr(merge, "record_landing_members", record)
    monkeypatch.setattr(merge, "landing_bookkeeping", Mock(side_effect=OSError("cleanup")))
    with pytest.raises(OSError, match="cleanup"):
        merge.land_entry(team, path, ports=ports)
    move.assert_called_once_with(ports, team, "two", "old")
    assert record.call_args.args[4] == [("a", "one"), ("b", "two")]
    assert not shared_files.exists(path)


def test_review_excludes_landed_and_previously_seen_commits(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    refs = ["refs/heads/landing", "refs/heads/integration"]
    monkeypatch.setattr(history, "landed_refs", Mock(return_value=refs))
    out = Mock(return_value="new\n")
    monkeypatch.setattr(history, "out", out)
    assert history.review_range(team, "tip", ["seen"], ports=ports) == ["new"]
    out.assert_called_once_with(ports, team.repo, "rev-list", "--no-merges", "tip", "--not", *refs, "seen")


def test_merged_base_is_remembered_for_two_dot_comparisons(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    ports.merged_base = Mock(return_value="both")
    ports.merged_bases = set()
    monkeypatch.setattr(history, "landed_refs", Mock(return_value=["landing", "integration"]))
    monkeypatch.setattr(history, "git", Mock(return_value=SimpleNamespace(returncode=0, stdout="tip")))
    assert history.own_base(team, team.repo, ports=ports) == "both"
    assert ports.merged_bases == {"both"}


def test_api_notices_go_once_to_affected_zone_and_replace_fixes(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    rec = {"wo": "work", "zone": "A"}
    monkeypatch.setattr(members, "interface_changes", Mock(return_value={"open": ["B"]}))
    monkeypatch.setattr(members, "api_delta", Mock(return_value={"removed": ["fn open"]}))
    tag = Mock()
    monkeypatch.setattr(members, "tag_wo", tag)
    for _ in range(2):
        members.queue_notices(team, rec, SimpleNamespace(fixes=["F#1"]), ports=ports)
    tag.assert_called_with(team, rec, None, ["F#1"], replace=True, ports=ports)
    assert rec["api"]["removed"] == ["fn open"]
    team.notify.assert_called_once()
    assert team.notify.call_args.args[:2] == ("Coordinator-B", "NOTE")


def test_security_change_waits_for_guard(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    assert stage3_reviewers(team) == ["Kong"]
    rec = {"wo": "api", "zone": "A", "files": ["A/auth/store.rs"]}
    row = dict(rec, reviewers={"Kong": "pending"})
    monkeypatch.setattr(requests, "stage3_record", Mock(return_value=row))
    entry = {"wo": "api"}
    notices = requests.queue_stage3(team, [rec], entry, "now", ports=ports)
    assert list(notices) == ["Kong"]
    assert entry["review"] == "pending"
    assert json.loads(shared_files.read_text(next(iter(shared_files.glob(team.dir / "queue", "*.json"))))) == entry


@pytest.mark.parametrize("v55", [False, True])
def test_real_failure_opens_validation_finding(shared_files, monkeypatch, v55):
    team, ports = review_case(shared_files)
    team.v55 = v55
    test = {"name": "a", "result": "fail", "seconds": 2}
    monkeypatch.setattr(findings, "all_findings", Mock(return_value=[]))
    opened = Mock()
    monkeypatch.setattr(findings, "open_validation_finding", opened)
    findings.apply_validation_findings(ports, team, "C", [test], "now")
    opened.assert_called_once_with(ports, team, "C", test, "now", None)


def test_open_records_skips_invalid_retired_and_vanished_orders(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    team.save_wo({"wo": "live"})
    team.save_wo({"wo": "retired.retired"})
    shared_files.write_text(team.wo_file("bad"), "{")
    paths = [*shared_files.glob(team.dir / "wo", "*.json"), team.wo_file("vanished")]
    monkeypatch.setattr(shared_files, "glob", Mock(return_value=paths))
    assert open_records(ports, team) == [(team.wo_file("live"), {"wo": "live"})]


@pytest.mark.parametrize("cwd,pid", [("/tree/sub", 4242), ("/tree-2", None), ("/other", None)])
def test_folder_liveness_requires_whole_directory_components(shared_files, cwd, pid):
    _, ports = review_case(shared_files)
    ports.pid = 42
    ports.proc.programs["lsof"] = lambda inv: (0, Result(0, f"p4242\nfcwd\nn{cwd}\n".encode()))
    assert live_cwd_pid(ports, Path("/tree")) == pid


@pytest.mark.parametrize("live,dirty,removed", [(True, False, False), (False, True, False), (False, False, True)])
def test_abandon_only_clean_inactive_folder_at_base(shared_files, monkeypatch, live, dirty, removed):
    team, ports = review_case(shared_files)
    rec = {"tree": "/tree", "wo": "work"}
    monkeypatch.setattr(ended, "live_cwd_pid", Mock(return_value=42 if live else None))
    monkeypatch.setattr(ended, "uncommitted", Mock(return_value=" M file" if dirty else ""))
    monkeypatch.setattr(ended, "_finish_ended_folders_own", Mock(return_value=False))
    remove, retire = Mock(), Mock()
    monkeypatch.setattr(ended, "remove_request_tree", remove)
    monkeypatch.setattr(ended, "retire_request", retire)
    ended._finish_ended_folders_finish(team, rec, ports=ports)
    assert remove.called == retire.called == removed
    if removed:
        retire.assert_called_once_with(ports, team, rec, "abandoned")


def test_failure_after_pass_creates_new_validation_request(shared_files):
    team, ports = review_case(shared_files)
    team.zones = {}
    for when, status in enumerate(["fail", "fail", "pass", "fail", "pass"]):
        findings.apply_validation_findings(ports, team, "tip", [dict(name="suite", result=status)], str(when))
    rows = json.loads(shared_files.read_text(team.dir / "findings/validation.json"))
    assert [(row["id"], row["state"], row["commits"]) for row in rows] == [
        ("validation#1", "closed", ["tip"]), ("validation#2", "closed", ["tip"])]
    assert team.notify.call_count == 2


def test_single_publish_routes_to_publisher_before_test_owner(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    team.v55, team.zones = True, {"web": ["web"], "app": ["app"]}
    monkeypatch.setattr(findings, "published_zone", Mock(return_value="app"))
    findings.open_validation_finding(ports, team, "commit123456", dict(name="web/test.py", result="fail"), "now")
    row, = json.loads(shared_files.read_text(team.dir / "findings/validation.json"))
    assert row["zone"] == "app"
    team.notify.assert_called_once_with("Coordinator-app", "REQUEST", "FIX-FORWARD validation#1 | zone app | "
        "test web/test.py | C commit1234 | web/test.py fails in validation at C commit1234. "
        "Route as a request for a lead; the fix goes up in the zone's next squash: "
        f"codeteam-land {team.manifest} squash app --fixes validation#1.")


@pytest.mark.parametrize("conflict", [False, True])
def test_member_merge_keeps_both_parents_or_reports_only_conflict_paths(shared_files, monkeypatch, conflict):
    team, ports = review_case(shared_files)
    ports.child_env = dict
    tree = SimpleNamespace(returncode=int(conflict), stdout="tree\na\nb\n\nmessage" if conflict else "tree\n")
    git = Mock(side_effect=[tree, SimpleNamespace(stdout="commit\n")])
    monkeypatch.setattr(merge, "git", git)
    monkeypatch.setattr(merge, "out", Mock(return_value="subject"))
    got = merge.merge_landing_member(team, "base", "previous", dict(wo="w", zone="A"), "tip", ports=ports)
    if conflict:
        assert got == (None, ["a", "b"]) and git.call_count == 1
    else:
        assert got == ("commit", [])
        assert git.call_args.args[2:8] == ("commit-tree", "tree", "-p", "previous", "-p", "tip")


def test_checked_out_integration_refuses_before_merge_and_preserves_the_queue(shared_files, monkeypatch, capsys):
    team, ports = review_case(shared_files)
    path = team.dir / "queue/one.json"
    ports.save_record(path, dict(wo="work", wos=["work"], tip="tip"))
    team.save_wo(dict(wo="work", zone="app"))
    ports.lane_entry_refused = ports.v54_orc_refusal = Mock(return_value=False)
    monkeypatch.setattr(merge, "integration_holders", Mock(return_value=["/busy"]))
    with pytest.raises(SystemExit) as refusal:
        merge.land_entry(team, path, ports=ports)
    assert refusal.value.code == 5 and shared_files.exists(path)
    assert capsys.readouterr() == ("", "landing or integration is checked out in /busy; only the landing tool moves them\n")


def test_checked_out_lab_base_moves_by_fast_forward_only(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    team.lab, team.landing = True, "main"
    shared_files.ensure_folder(team.repo)
    monkeypatch.setattr(workspace, "integration_holders", Mock(return_value=[str(team.repo)]))
    git = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(workspace, "git", git)
    record = Mock()
    monkeypatch.setattr(workspace, "record_positions", record)
    assert workspace.move_landing(ports, team, "tip", "old")
    git.assert_called_once_with(ports, team.repo, "merge", "--ff-only", "-q", "tip",
                                check=False, env={"CODETEAM_LAND_TOOL": "1"})
    record.assert_called_once_with(ports, team, {"refs/heads/main": "tip"}, "land")


def test_second_member_conflict_bounces_entire_set_without_moving_landing(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    ports.lane_entry_refused = ports.v54_orc_refusal = Mock(return_value=False)
    path = team.dir / "queue/set.json"
    ports.save_record(path, {"wo": "a", "base": "base"})
    rows = [dict(wo=name, files=["shared"]) for name in ("a", "b")]
    for rec in rows:
        team.save_wo(rec)
    monkeypatch.setattr(merge, "entry_members", Mock(return_value=[("a", "A"), ("b", "B")]))
    monkeypatch.setattr(merge, "integration_holders", Mock(return_value=[]))
    monkeypatch.setattr(merge, "out", Mock(return_value="old"))
    monkeypatch.setattr(merge, "merge_landing_member", Mock(side_effect=[("one", []), (None, ["shared"])]))
    monkeypatch.setattr(merge, "conflicting_landings", Mock(return_value=["prior"]))
    bounce, move = Mock(return_value=2), Mock()
    monkeypatch.setattr(merge, "landing_conflict", bounce)
    monkeypatch.setattr(merge, "move_landing", move)
    assert merge.land_entry(team, path, ports=ports) == 2
    bounce.assert_called_once_with(team, path, rows, ["shared"], "b", ["prior", "a"], ports=ports)
    move.assert_not_called()


def test_validation_tracks_each_failing_commit_until_the_passing_fix(shared_files):
    team, ports = review_case(shared_files)
    team.zones = {}
    for commit, status in [("bad", "fail"), ("worse", "fail"), ("worse", "fail"), ("fixed", "pass")]:
        findings.apply_validation_findings(ports, team, commit, [dict(name="suite", result=status)], "now")
    row, = json.loads(shared_files.read_text(team.dir / "findings/validation.json"))
    assert row["commits"] == ["bad", "worse"]
    assert row["closed_at"] == "fixed" and row["state"] == "closed"
    team.notify.assert_called_once()
