# codechi:test zit
"""Published squash messages, retries and notification policy on in-memory team records."""
import json

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.findings.squash import file_squash_fix_forwards
from dan.landing.folders.coordinators import zone_coordinator
from dan.testing.landing_folders import folder_case

LINES = [
    "a/file:12 sev 2 (a): the thing is wrong.",
    "b/file:3, sev 1 boundary (a): an interface flaw.",
]


@pytest.fixture
def publication():
    messages = {"s1": ["subject", "", *["FIX-FORWARD: " + line for line in LINES]], "s2": ["next"]}
    ports = folder_case(zone_coordinator=zone_coordinator)
    team = RequestTeam(ports)
    team.m["assistants"] = [{"name": "Designer", "role": "designer"}]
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
        ("Designer", "NOTE", "FINDING first#1"), ("Designer", "NOTE", "FINDING first#2")]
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
    assert len(team.notifications) == 2 and team.notifications[-1][0] == "Designer"
    assert not team.files.exists(pending)


def test_unreadable_squash_does_not_block_other_changes(publication, capsys):
    publish, team, messages, findings, pending = publication
    lines = messages.pop("s1")
    publish()
    assert "pending for first" in capsys.readouterr().err
    messages["s2"] = ["FIX-FORWARD: b/file:1 sev 2 (orc): review"]
    publish("second", "b", "s2", "main2")
    assert team.notifications[0][0] == "Designer"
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
