# codechi:test zit
"""Reviewers after publish, tool-made records and the first-time report."""
import json
from unittest.mock import Mock

import pytest
from dan.landing.review import features, requests
from dan.testing.landing_review import review_case


def test_owners_excludes_guard_and_perkins_from_default_and_configuration(shared_files):
    team, _ = review_case(shared_files)
    assert features.owners(team) == ["Nagatha"]
    team.cfg["review_after"] = {"owners": ["Kong", "Nagatha", "unknown", "Perkins"]}
    assert features.owners(team) == ["Nagatha"]


def test_pure_tool_made_reason_requires_record_and_every_trailer(shared_files):
    _, ports = review_case(shared_files)
    assert requests.tool_made_reason({"wo": "docs-x"}, [ports.MADE_BY], ports=ports) is None
    rec = {"made_by": "codeteam-land"}
    assert requests.tool_made_reason(rec, ["change"], ports=ports) is None
    assert requests.tool_made_reason(rec, [ports.MADE_BY, "change"], ports=ports) is None
    assert requests.tool_made_reason(rec, ["change\n\nMade-By: codeteam-land"], ports=ports) == "made by codeteam-land"


@pytest.mark.parametrize("state,days,expected", [("open", 1, "no"), ("dropped", 1, "pending"),
                                                ("dropped", 0, "yes"), ("closed", 1, "no")])
def test_first_time_excludes_dropped_findings_and_waits_out_window(shared_files, monkeypatch, capsys, state, days, expected):
    from types import SimpleNamespace
    from dan.landing.review import reports

    team, ports = review_case(shared_files)
    at = "1970-01-01T00:00:00+00:00"
    rows = [dict(hash="tip", time=at, wos=["work"])]
    findings = [dict(id="feature#1", time=at, wos=["work"], state=state)]
    monkeypatch.setattr(reports, "read_landing_rows", Mock(return_value=rows))
    monkeypatch.setattr(reports, "all_findings", Mock(return_value=findings))
    reports.cmd_first_time(team, SimpleNamespace(days=days, since=None, json=True), ports=ports)
    row, = json.loads(capsys.readouterr().out)
    assert row["first_time"] == expected
    assert row["findings"] == ([] if state == "dropped" else ["feature#1"])
