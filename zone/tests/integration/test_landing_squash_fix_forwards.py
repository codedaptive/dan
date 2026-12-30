# codechi:test zit
"""Published squash messages, retries and notification policy on in-memory team records."""
import json
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.findings.squash import file_squash_fix_forwards
from dan.landing.land_files import LANDING_FILE
from dan.landing.positions.accept import accepted_publications
from dan.landing.publication.followups import close_published_fixes
from dan.landing.publication.rows import published_row
from dan.landing.review.publications import published_rows
from dan.model.git import Commit
from dan.model.process import Result
from dan.program.wujiflow import LandingHistory
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.landing_folders import folder_case

LINES = [
    "a/file:12 sev 2 (a): the thing is wrong.",
    "b/file:3, sev 1 boundary (a): an interface flaw.",
]


@pytest.fixture
def publication():
    messages = {"s1": ["subject", "", *["FIX-FORWARD: " + line for line in LINES]], "s2": ["next"]}
    ports = folder_case(zone_coordinator=lambda team, zone: f"Coord-{zone}")
    team = RequestTeam(ports)
    team.ports = ports
    team.m["assistants"] = [{"name": "Designer-Dan", "role": "designer"}]
    team.zones = {"a": ["a"], "b": ["b"]}
    ports.files.ensure_folder(team.dir / "findings")

    def header(folder, revision):
        assert folder == team.repo
        return [], messages[revision]

    ports.commit_header = header

    def publish(change="first", zone="a", squash="s1", target="main1"):
        file_squash_fix_forwards(ports, team, team.repo, {"zone": zone, "commit": squash},
                                 {"change_id": change, "commit": target})

    return publish, team, messages, team.dir / "findings/first.json", team.dir / "squash-fix-forwards.json"


def test_resume_files_once_on_published_commit(publication, capsys):
    publish, team, messages, findings, pending = publication
    messages["s1"].extend([" FIX-FORWARD: ignored", "FIX-FORWARD: " + LINES[0]])
    publish()
    publish()
    rows = json.loads(team.files.read_text(findings))
    assert [(r["id"], r["where"], r["severity"], r["kind"], r["what"], r["line"]) for r in rows] == [
        ("first#1", "a/file:12", 2, "other", "the thing is wrong.", LINES[0]),
        ("first#2", "b/file:3", 1, "boundary", "an interface flaw.", LINES[1]),
    ]
    assert all(r["by"] == "squash-fix-forward" and r["feature"] == r["change_id"] == "first"
               and r["commit"] == "main1" and r["zone"] == "a" and r["state"] == "open" for r in rows)
    assert [(to, kind, text.split(" | ")[0]) for to, kind, text in team.notifications] == [
        ("Designer-Dan", "NOTE", "FIX-FORWARD first#1"), ("Designer-Dan", "NOTE", "FIX-FORWARD first#2")]
    assert not team.files.exists(pending)
    assert not capsys.readouterr().err


@pytest.mark.parametrize("damaged", ["not json", "{}", "null"])
def test_next_publish_retries_original_squash(publication, damaged, capsys):
    publish, team, _, findings, pending = publication
    team.files.write_text(findings, damaged)
    publish()
    assert team.files.read_text(findings) == damaged
    assert not team.notifications
    assert json.loads(team.files.read_text(pending)) == {"first": {"zone": "a", "squash": "s1", "commit": "main1"}}
    assert capsys.readouterr().err.count("first not filed: FIX-FORWARD:") == 2
    team.files.write_text(findings, "[]")
    publish("second", "b", "s2", "main2")
    rows = json.loads(team.files.read_text(findings))
    assert [(r["line"], r["commit"]) for r in rows] == [(line, "main1") for line in LINES]
    assert len(team.notifications) == 2
    assert not team.files.exists(pending)
    assert not capsys.readouterr().err


def test_partial_filing_preserves_existing_rows_and_retries_only_missing(publication, capsys):
    publish, team, messages, findings, pending = publication
    old = {"id": "first#1", "where": "a/file:12", "what": "the thing is wrong."}
    team.files.write_text(findings, json.dumps([old]))
    messages["s1"].insert(1, "FIX-FORWARD: ")
    publish()
    assert team.files.exists(pending)
    assert "first not filed:" in capsys.readouterr().err
    assert len(team.notifications) == 1
    messages["s1"][1] = "FIX-FORWARD: b/next:2 sev 2 (unknown): next"
    publish()
    prior, second, third = json.loads(team.files.read_text(findings))
    assert prior == old and second["line"] == LINES[1]
    assert (third["id"], third["zone"]) == ("first#3", "b")
    assert len(team.notifications) == 2 and team.notifications[-1][:2] == ("Designer-Dan", "NOTE")
    assert not team.files.exists(pending)


def test_unreadable_squash_does_not_block_other_changes(publication, capsys):
    publish, team, messages, findings, pending = publication
    lines = messages.pop("s1")
    publish()
    assert "pending for first" in capsys.readouterr().err
    messages["s2"] = ["FIX-FORWARD: b/file:1 sev 2 (orc): review"]
    publish("second", "b", "s2", "main2")
    assert team.notifications[0][:2] == ("Designer-Dan", "NOTE")
    assert list(json.loads(team.files.read_text(pending))) == ["first"]
    messages["s1"] = lines
    publish()
    assert team.files.exists(findings) and not team.files.exists(pending)


def test_damaged_queue_is_preserved(publication, capsys):
    publish, team, _, findings, pending = publication
    team.files.write_text(pending, "{")
    publish()
    assert "squash fix-forwards not kept:" in capsys.readouterr().err
    assert team.files.read_text(pending) == "{" and not team.files.exists(findings)


def test_routing_failure_does_not_requeue_filed_lines(publication, capsys):
    publish, team, _, findings, pending = publication

    def unavailable(*args):
        raise OSError("offline")

    team.notify = unavailable
    publish()
    publish()
    assert capsys.readouterr().err.count("filed but not routed:") == 2
    assert len(json.loads(team.files.read_text(findings))) == 2
    assert not team.files.exists(pending)


def test_a_line_whose_path_no_zone_owns_belongs_to_the_squash_zone(publication):
    publish, team, messages, findings, pending = publication
    messages["s1"] = ["subject", "", "FIX-FORWARD: rust/src/core/x.rs:4 sev 1: relative to the zone folder.",
                      "FIX-FORWARD: rust: no path at all.", "FIX-FORWARD: b/file:3 sev 2: owned from the top."]
    publish(zone="a")
    rows = json.loads(team.files.read_text(findings))
    assert [(r["where"], r["zone"]) for r in rows] == [
        ("rust/src/core/x.rs:4", "a"), ("rust", "a"), ("b/file:3", "b")]


def test_severity_reads_with_or_without_a_space(publication):
    publish, team, messages, findings, pending = publication
    messages["s1"] = ["subject", "", "FIX-FORWARD: a/x.py:1 sev2 boundary: no space.",
                      "FIX-FORWARD: a/y.py:2 sev 1: with a space.", "FIX-FORWARD: a/z.py:3: no severity."]
    publish(zone="a")
    rows = json.loads(team.files.read_text(findings))
    assert [(r["where"], r["severity"], r["kind"]) for r in rows] == [
        ("a/x.py:1", 2, "boundary"), ("a/y.py:2", 1, "other"), ("a/z.py:3", 3, "other")]


def test_numbered_block_files_items_once_across_blank_lines_and_crlf(publication, capsys):
    publish, team, messages, findings, pending = publication
    messages["s1"] = [
        "subject\r", "", "FIX-FORWARD:\r", "   \r", f"  1. {LINES[0]}\r", "\r", f"  2) {LINES[1]}\r",
        "Wuji-Change-Id: first\r", "1. unrelated prose", f"FIX-FORWARD: {LINES[0]}",
    ]
    publish()
    assert [row["line"] for row in json.loads(team.files.read_text(findings))] == LINES
    assert len(team.notifications) == 2
    assert not team.files.exists(pending)
    assert not capsys.readouterr().err


def test_malformed_items_report_message_lines_and_leave_valid_neighbors(publication, capsys):
    publish, team, messages, findings, pending = publication
    messages["s1"] = [
        "subject", "", f"FIX-FORWARD: 1) {LINES[0]}", "  2)  \r", "  3. : missing location",
        f"  4. {LINES[1]}", "FIX-FORWARD: a/path:4 sev 2:", "FIX-FORWARD:", "",
    ]
    publish()
    errors = capsys.readouterr().err.splitlines()
    assert len(errors) == 4
    for number, error in zip((4, 5, 7, 8), errors, strict=True):
        assert f"line {number}" in error and "IndexError" not in error
    assert [row["line"] for row in json.loads(team.files.read_text(findings))] == LINES
    assert team.files.exists(pending)
    publish()
    assert len(team.notifications) == 2


@pytest.mark.parametrize("prefix", ["- ", "", "* "])
def test_block_stops_before_joined_requests(publication, prefix, capsys):
    publish, team, messages, findings, pending = publication
    items = [LINES[0], "a/file _builder sev 2: named symbol", LINES[1]]
    messages["s1"] = ["subject", "", "FIX-FORWARD:", *(prefix + line for line in items),
                      "", "- rwt-joined: request summary", "Wuji-Change-Id: first"]
    publish()
    assert [row["line"] for row in json.loads(team.files.read_text(findings))] == items
    assert not team.files.exists(pending)
    assert not capsys.readouterr().err


@pytest.mark.parametrize("case", [
    "accept-files-once", "accept-rerun-files-nothing", "publish-after-accept-adds-nothing",
    "verb-files-once", "hand-row-not-duplicated", "verb-unknown", "verb-not-landed",
    "squash-ref-at-published-removed", "squash-ref-unpublished-change-kept", "squash-ref-absent-noop",
    "squash-ref-void-rework-withdrawn", "squash-ref-void-but-waiting-kept",
])
def test_accept_and_file_fix_forwards(publication, case):
    publish, team, messages, findings, _ = publication
    ports = team.ports
    repo = str(team.repo)
    store = ports.git_history.init(repo)
    ref = "refs/wuji/squash/a"
    wuji = ports.history.wuji
    wuji.git = ports.git_history
    wuji.config = (team.repo, "main", "integration", team.zones, "origin", (), ())
    ports.history = LandingHistory(ports.git_history, ports.git_history, wuji, ports.files, ports.clock,
                                   lambda: "", lambda: (123, "test"))
    ports.files.ensure_folder(team.repo / ".git")
    if case == "squash-ref-at-published-removed":
        store.refs[ref] = "s1"
    elif case in ("squash-ref-unpublished-change-kept", "squash-ref-void-rework-withdrawn",
                  "squash-ref-void-but-waiting-kept"):
        commit = "newer" if case == "squash-ref-unpublished-change-kept" else "rework"
        change = "second" if commit == "newer" else "first"
        trailer = f"Wuji-Change-Id: {change}"
        messages[commit] = ["subject", "", trailer]
        store.commits[commit] = Commit(commit, "tree", (), 100, "Dan", f"subject\n\n{trailer}\n", "", (trailer,))
        store.refs[ref] = commit
        wuji.squashes["a"] = {"change_id": change, "commit": commit}
    if case == "squash-ref-void-but-waiting-kept":
        team.save_record(team.dir / LANDING_FILE, {"batch": [{"change_id": "first", "zone": "a"}]})
    if case == "squash-ref-void-rework-withdrawn":
        ports.files.ensure_folder(team.dir / "approvals")
        team.save_record(team.dir / "approvals/rework.json", {"commit_id": "rework", "zone": "a"})
        team.save_record(team.dir / "approvals/s1.json", {"commit_id": "s1", "zone": "a", "published": True})
    ports.output = print
    ports.error = print
    ports.docs_queue = Mock()
    ports.published_row = partial(published_row, ports)
    ports.close_published_fixes = partial(close_published_fixes, ports)

    def git(invocation):
        args = invocation.argv
        if "update-ref" in args:
            index = args.index("update-ref")
            ports.git_history.update_ref(repo, args[index + 1], args[index + 2])
        if "--is-ancestor" in args and "rework" in args:
            return 0, Result(1, b"")
        return 0, Result(0, b"main1\n" if "rev-list" in args else b"")

    ports.proc.programs["git"] = git
    ports.history_git = lambda args, folder: SimpleNamespace(
        stdout="base\nsubject\nWuji-Squash-Of: source\n" if "-1" in args else ""
    )
    messages["s1"].extend(["Wuji-Change-Id: first", "Wuji-Zone: a"])
    messages["main1"] = ["land first (a)"]
    ports.commit_header = lambda folder, rev: (
        (["base", "s1"] if rev == "main1" else ["base"]), messages[rev]
    )
    old = {"refs/heads/main": "base"}
    current = {"refs/heads/main": "main1"}
    hand = {
        "id": "first#1", "by": "Kong", "where": "lib/dan/hooks/zone_guard/workshop_refusal.py:30",
        "severity": 2, "kind": "spec", "what": "a glob workshop entry (docs/*.md) is not caught by exists, so a folder holding only glob-matched entries can be removed.",
        "state": "open", "feature": "first", "change_id": "first", "commit": "main1", "zone": "a",
    }
    if case == "hand-row-not-duplicated":
        team.files.write_text(findings, json.dumps([hand]))
        messages["s1"] = [
            "subject", "Wuji-Change-Id: first", "Wuji-Zone: a",
            "FIX-FORWARD: lib/dan/hooks/zone_guard/workshop_refusal.py:30 sev 2 (hooks) spec: a glob workshop entry (docs/*.md) is not caught by exists, so a folder holding only glob-matched entries can be removed.",
            "FIX-FORWARD: lib/dan/hooks/zone_guard/workshop_refusal.py:30 sev 3 (hooks) other: the existence check is case-exact while matching is case-folded.",
        ]
    if case.startswith("verb-"):
        from dan.landing.positions.file_fix_forwards import cmd_file_fix_forwards

        team.files.write_text(team.dir / PUBLISHED_FILE, "".join(json.dumps(row) + "\n" for row in [
            {"change_id": "first", "zone": "a", "commit": "older", "landed": "s1"},
            {"change_id": "first", "zone": "a", "commit": "main1", "landed": "main1"},
            {"change_id": "second", "zone": "b", "commit": "main2", "landed": "s2"},
        ]))
        changes = ["fir"]
        if case != "verb-files-once":
            changes.append("missing" if case == "verb-unknown" else "second")
            with pytest.raises(SystemExit) as failure:
                cmd_file_fix_forwards(ports, team, SimpleNamespace(changes=changes))
            assert failure.value.code == 1
            assert not team.files.exists(findings)
            return
        cmd_file_fix_forwards(ports, team, SimpleNamespace(changes=changes))
    else:
        accepted_publications(ports, team, old, current)
    if case.startswith("squash-ref-"):
        expected = {
            "squash-ref-unpublished-change-kept": {ref: "newer"},
            "squash-ref-void-but-waiting-kept": {ref: "rework"},
        }.get(case, {})
        assert ports.git_history.refs(repo, (ref,)) == expected
        if case == "squash-ref-void-rework-withdrawn":
            assert ports.git_history.refs(repo, ("refs/archive/squash/first",)) == {
                "refs/archive/squash/first": "rework"
            }
            assert json.loads(team.files.read_text(team.dir / "withdrawn/first.json"))["commit_id"] == "rework"
            assert not team.files.exists(team.dir / "approvals/rework.json")
            assert team.files.exists(team.dir / "approvals/s1.json")
        elif case in ("squash-ref-unpublished-change-kept", "squash-ref-void-but-waiting-kept"):
            change = "second" if case == "squash-ref-unpublished-change-kept" else "first"
            assert not ports.git_history.refs(repo, (f"refs/archive/squash/{change}",))
            assert not team.files.exists(team.dir / "withdrawn" / f"{change}.json")
    rows = json.loads(team.files.read_text(findings)) if team.files.exists(findings) else []
    if case == "hand-row-not-duplicated":
        assert rows[:1] == [hand]
        assert [(r["id"], r["where"], r["severity"], r["kind"], r["what"], r["commit"]) for r in rows[1:]] == [
            ("first#2", "lib/dan/hooks/zone_guard/workshop_refusal.py:30", 3, "other",
             "the existence check is case-exact while matching is case-folded.", "main1")
        ]
        return
    assert [(r["id"], r["where"], r["what"], r["commit"]) for r in rows] == [
        ("first#1", "a/file:12", "the thing is wrong.", "main1"),
        ("first#2", "b/file:3", "an interface flaw.", "main1"),
    ]
    if case == "accept-rerun-files-nothing":
        accepted_publications(ports, team, old, current)
        accepted_publications(ports, team, current, current)
        assert len(published_rows(ports, team)) == 1
    elif case == "publish-after-accept-adds-nothing":
        publish(target="main1")
    elif case == "verb-files-once":
        cmd_file_fix_forwards(ports, team, SimpleNamespace(changes=["fir"]))
        assert not team.files.exists(team.dir / "findings/second.json")
    assert json.loads(team.files.read_text(findings)) == rows
