# codechi:test rit
"""Counts include past findings, sent-back rounds and G2 failures without changing the records."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.findings import counts
from dan.testing.landing_review import review_case


@pytest.fixture
def case(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    ports.output = print
    ports.sent_back_records = Mock(return_value=[])
    monkeypatch.setattr(counts, "all_findings", Mock(return_value=[]))
    return team, ports, SimpleNamespace(zone=None, until=None, json=False)


@pytest.mark.parametrize("zone,until,extra,json_output,expected", [
    (None, None, 0, False, ("4: land/findings 3, sent-back 1", "comment 2, (none) 1, test 1",
                            "comment-false 2, (none) 1, code-wrong 1", "Kong 3, Nagatha 1")),
    ("app", None, 0, False, ("3: land/findings 2, sent-back 1", "(none) 1, comment 1, test 1",
                             "comment-false 2, (none) 1", "Kong 2, Nagatha 1")),
    (None, "2026-11-16T17:40:00+00:00", 0, False, ("3: land/findings 2, sent-back 1", "comment 2, (none) 1",
                                                    "comment-false 2, code-wrong 1", "Kong 3")),
    pytest.param(None, None, 4, False, ("8: land/findings 7, sent-back 1", "test 5, comment 2, (none) 1",
                                        "(none) 5, comment-false 2, code-wrong 1",
                                        "combined integration tests 4, Kong 3, Nagatha 1"), id="combined-integration-text"),
    pytest.param(None, None, 4, True, {"G7": 4, "Kong": 3, "Nagatha": 1}, id="combined-integration-json"),
])
def test_counts_filter_each_source_including_closed_and_dropped(case, capsys, zone, until, extra, json_output, expected):
    team, ports, args = case
    args.zone, args.until, args.json = zone, until, json_output
    rows = [
        dict(kind="comment", by="Kong", what="Reason: comment-false. x", zone="app", time="2026-11-16T11:40-06:00", state="closed"),
        dict(kind="test", by="Nagatha", what="no tag", zone="app", time="2026-11-16T11:50-06:00", state="dropped"),
        dict(kind="comment", by="Kong", what="Reason: code-wrong. y", zone="cli", time="2026-11-16T10:00-06:00", state="open"),
    ]
    rows.extend([dict(kind="test", by="G7", what="missing")] * extra)
    sent = [dict(zone="app", time="2026-11-16T09:00-06:00", findings=[{"what": "Reason: comment-false. z"}])]
    if until:
        rows.extend([{}, {"time": "bad"}])
        sent.extend([{"findings": [{}]}, {"time": "bad", "findings": [{}]}])
    ports.sent_back_records.return_value = sent
    counts.all_findings.return_value = rows
    counts.cmd_findings_count(ports, team, args)
    output = capsys.readouterr().out
    if json_output:
        assert json.loads(output)["by"] == expected
    else:
        totals, kinds, reasons, raisers = expected
        assert output == (f"findings {totals}, change review 0\nby kind: {kinds}\n"
                          f"by Reason: {reasons}\nby raiser: {raisers}\n")


def test_naive_until_includes_exact_local_time(case, capsys):
    team, ports, args = case
    args.until = "2026-11-16T11:46"
    counts.all_findings.return_value = [dict(kind="test", by="Kong", time=args.until),
                                        dict(kind="bug", by="Nagatha", time="2026-11-16T11:47")]
    counts.cmd_findings_count(ports, team, args)
    assert capsys.readouterr().out == ("findings 1: land/findings 1, sent-back 0, change review 0\n"
                                       "by kind: test 1\nby Reason: (none) 1\nby raiser: Kong 1\n")


@pytest.mark.parametrize("jin", [False, True])
@pytest.mark.parametrize("rows,expected", [
    ([{"receipt": "abc"}, {"receipt": "def"}, {"receipt": "none"}, {"receipt": None}, {}],
     [("(not given)", 2), ("id", 2), ("none", 1)]), ([], []),
])
def test_receipt_counts_only_for_jin_teams(case, capsys, jin, rows, expected):
    team, ports, args = case
    team.m["land"] = {"root_files": ["jin.toml"] if jin else []}
    args.json = True
    counts.all_findings.return_value = rows
    counts.cmd_findings_count(ports, team, args)
    data = json.loads(capsys.readouterr().out)
    assert ("receipt" in data) == jin
    if jin:
        assert list(data["receipt"].items()) == expected


def test_empty_count_creates_no_sent_back_folder(case, capsys):
    team, ports, args = case
    counts.cmd_findings_count(ports, team, args)
    assert capsys.readouterr().out == "no findings\n"
    assert not ports.files.exists(team.dir / "sent-back")


@pytest.mark.parametrize("zone,until,total", [(None, None, 2), ("other", None, 0), ("app", "2026-11-24T10:30Z", 1)])
def test_removed_folder_reviews_count_without_rewriting_history(case, zone, until, total, capsys):
    team, ports, args = case
    args.zone, args.until, args.json = zone, until, True
    path = team.dir / "reviews/app.jsonl"
    rows = [dict(zone="app", time=f"2026-11-24T{hour}:00Z", findings=[dict(reason="code-wrong")])
            for hour in (10, 11)]
    original = '{"torn":\n{"findings":[null]}\n' + "".join(json.dumps(row) + "\n" for row in rows)
    ports.files.write_text(path, original)
    counts.cmd_findings_count(ports, team, args)
    assert json.loads(capsys.readouterr().out) == dict(total=total, findings=0, sent_back=0, g2=total,
        kind={}, reason={"code-wrong": total} if total else {}, by={})
    assert ports.files.read_text(path) == original


@pytest.mark.parametrize("zone", [None, "cli"])
@pytest.mark.parametrize("until", [None, "2026-11-16T09:30:00-06:00"])
def test_rounds_use_the_zone_and_time_of_each_review(case, capsys, zone, until):
    team, ports, args = case
    args.zone, args.until, args.json = zone, until, True
    ports.sent_back_records.return_value = [
        dict(zone="app", time="2026-11-16T10:00:00-06:00", findings=[{"what": "third"}]),
        dict(zone="cli", time="2026-11-16T09:00:00-06:00", findings=[{"what": "first"}, {"what": "second"}]),
    ]
    counts.cmd_findings_count(ports, team, args)
    result = json.loads(capsys.readouterr().out)
    assert result["total"] == result["sent_back"] == (2 if zone or until else 3)
