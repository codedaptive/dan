# codechi:test zit
"""Record and branch boundaries of review, landing and recovery."""
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.landing.folders.changes import live_cwd_pid
from dan.landing.hook.attributes import guarded_refs
from dan.landing.review import ended, history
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


def test_review_excludes_landed_and_previously_seen_commits(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    refs = ["refs/heads/landing", "refs/heads/integration"]
    monkeypatch.setattr(history, "landed_refs", Mock(return_value=refs))
    out = Mock(return_value="new\n")
    monkeypatch.setattr(history, "out", out)
    assert history.review_range(team, "tip", ["seen"], ports=ports) == ["new"]
    out.assert_called_once_with(ports, team.repo, "rev-list", "--no-merges", "tip", "--not", *refs, "seen")


def test_real_failure_opens_validation_finding(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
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
    team.zones = {"web": ["web"], "app": ["app"]}
    monkeypatch.setattr(findings, "published_zone", Mock(return_value="app"))
    findings.open_validation_finding(ports, team, "commit123456", dict(name="web/test.py", result="fail"), "now")
    row, = json.loads(shared_files.read_text(team.dir / "findings/validation.json"))
    assert row["zone"] == "app"
    team.notify.assert_called_once_with("Coordinator-app", "REQUEST", "FIX-FORWARD validation#1 | zone app | "
        "test web/test.py | C commit1234 | web/test.py fails in validation at C commit1234. "
        "Route as a request for a lead; the fix goes up in the zone's next squash: "
        f"codeteam-land {team.manifest} squash app --fixes validation#1.")


def test_validation_tracks_each_failing_commit_until_the_passing_fix(shared_files):
    team, ports = review_case(shared_files)
    team.zones = {}
    for commit, status in [("bad", "fail"), ("worse", "fail"), ("worse", "fail"), ("fixed", "pass")]:
        findings.apply_validation_findings(ports, team, commit, [dict(name="suite", result=status)], "now")
    row, = json.loads(shared_files.read_text(team.dir / "findings/validation.json"))
    assert row["commits"] == ["bad", "worse"]
    assert row["closed_at"] == "fixed" and row["state"] == "closed"
    team.notify.assert_called_once()
