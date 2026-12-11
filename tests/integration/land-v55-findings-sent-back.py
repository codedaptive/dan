"""Findings command joined to real v5.5 sent-back and approval records.

Over 150 lines to keep complete literal JSON outcomes for the nine format/filter/time inputs;
setup is shared, and no last data-field proof is dropped or computed from production for size.
"""

import json
import sys

import pytest


@pytest.mark.parametrize("as_json", [False, True], ids=["text", "json"])
def test_v55_output_contains_both_lists(sent_back_findings, capsys, as_json):
    case = sent_back_findings
    case.finding()
    case.held()
    case.cl.cmd_findings(case.team, case.args(json=as_json))
    out = capsys.readouterr().out
    if as_json:
        assert json.loads(out) == {
            "findings": [
                {
                    "id": "feature#1",
                    "state": "open",
                    "severity": 2,
                    "kind": "bug",
                    "zone": "app",
                    "wos": ["wo1"],
                    "by": "reviewer",
                    "also": ["peer"],
                    "where": "old.py:1",
                    "what": "old problem",
                }
            ],
            "sent_back": [
                {
                    "change_id": "alpha",
                    "commit_id": "1234567890abcdef",
                    "zone": "app",
                    "where": "new.py:2",
                    "severity": 1,
                    "what": "new problem",
                    "time": "2026-11-14T10:00:00-06:00",
                }
            ],
        }
    else:
        assert out == (
            "feature#1  open  sev 2 bug  zone app  wos wo1  by reviewer+peer  old.py:1: old problem\n"
            "sent-back alpha at 1234567890ab  sev 1  zone app  new.py:2: new problem\n"
        )


def test_v55_text_held_alone_does_not_say_no_findings(sent_back_findings, capsys):
    case = sent_back_findings
    case.held()
    case.cl.cmd_findings(case.team, case.args())
    assert capsys.readouterr().out == "sent-back alpha at 1234567890ab  sev 1  zone app  new.py:2: new problem\n"


def test_v55_text_empty_says_no_findings(sent_back_findings, capsys):
    case = sent_back_findings
    case.cl.cmd_findings(case.team, case.args())
    assert capsys.readouterr().out == "no findings\n"


def test_v55_text_truncates_held_what_at_100(sent_back_findings, capsys):
    case = sent_back_findings
    case.held(what="0123456789" * 11)
    case.cl.cmd_findings(case.team, case.args())
    assert capsys.readouterr().out == (
        "sent-back alpha at 1234567890ab  sev 1  zone app  new.py:2: "
        "0123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789\n"
    )


def test_v55_zone_filters_both_lists(sent_back_findings, capsys):
    case = sent_back_findings
    case.finding()
    case.write(
        "findings",
        "other",
        [
            {
                "id": "other#1",
                "state": "open",
                "severity": 3,
                "kind": "bug",
                "zone": "other",
                "wos": [],
                "by": "r",
                "also": [],
                "where": "other.py:1",
                "what": "other",
            }
        ],
    )
    case.held()
    case.held("zeta", "other")
    case.cl.cmd_findings(case.team, case.args(zone="app", json=True))
    assert json.loads(capsys.readouterr().out) == {
        "findings": [
            {
                "id": "feature#1",
                "state": "open",
                "severity": 2,
                "kind": "bug",
                "zone": "app",
                "wos": ["wo1"],
                "by": "reviewer",
                "also": ["peer"],
                "where": "old.py:1",
                "what": "old problem",
            }
        ],
        "sent_back": [
            {
                "change_id": "alpha",
                "commit_id": "1234567890abcdef",
                "zone": "app",
                "where": "new.py:2",
                "severity": 1,
                "what": "new problem",
                "time": "2026-11-14T10:00:00-06:00",
            }
        ],
    }


def test_v55_open_filters_v54_but_keeps_held(sent_back_findings, capsys):
    case = sent_back_findings
    case.write(
        "findings",
        "feature",
        [
            {
                "id": "feature#1",
                "state": "closed",
                "severity": 2,
                "kind": "bug",
                "zone": "app",
                "wos": [],
                "by": "r",
                "also": [],
                "where": "old.py:1",
                "what": "old",
            }
        ],
    )
    case.held()
    case.cl.cmd_findings(case.team, case.args(open=True, json=True))
    assert json.loads(capsys.readouterr().out) == {
        "findings": [],
        "sent_back": [
            {
                "change_id": "alpha",
                "commit_id": "1234567890abcdef",
                "zone": "app",
                "where": "new.py:2",
                "severity": 1,
                "what": "new problem",
                "time": "2026-11-14T10:00:00-06:00",
            }
        ],
    }


@pytest.mark.parametrize("as_json", [False, True], ids=["text", "json"])
def test_v55_approved_since_absent_earlier_approval_kept(sent_back_findings, capsys, as_json):
    case = sent_back_findings
    case.held()
    case.approve("alpha", "2026-11-14T16:00:00+00:00")
    case.held("zeta", "other")
    case.approve("zeta", "2026-11-14T09:00:00-06:00")
    case.cl.cmd_findings(case.team, case.args(json=as_json))
    out = capsys.readouterr().out
    if as_json:
        assert json.loads(out) == {
            "findings": [],
            "sent_back": [
                {
                    "change_id": "zeta",
                    "commit_id": "1234567890abcdef",
                    "zone": "other",
                    "where": "new.py:2",
                    "severity": 1,
                    "what": "new problem",
                    "time": "2026-11-14T10:00:00-06:00",
                }
            ],
        }
    else:
        assert out == "sent-back zeta at 1234567890ab  sev 1  zone other  new.py:2: new problem\n"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", *sys.argv[1:]]))
