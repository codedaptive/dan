# codechi:test zit
"""Feature owners, review rounds and the durable member record."""
import json
from unittest.mock import Mock, patch

import pytest
from dan.landing.review import bookkeeping, features, requests
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case


def test_after_landing_records_feature_rounds_without_guard_handoff(shared_files):
    team, ports = review_case(shared_files)
    ports.now = lambda: "landed-time"
    record = {"wo": "api", "zone": "A", "landed_commit": "landed-hash"}
    with patch.object(features, "features_due") as due:
        features.after_landing(team, [record], ports=ports)
    saved = json.loads(shared_files.read_text(team.dir / "features" / "api.json"))
    assert saved["landed"] == [{"wo": "api", "zone": "A", "hash": "landed-hash", "time": "landed-time", "review": "before"}]
    due.assert_called_once_with(team, ports=ports)


def test_after_landing_with_feature_rounds_disabled_sends_nothing(shared_files):
    team, ports = review_case(shared_files)
    team.cfg["review_after"] = {"enabled": False}
    features.after_landing(team, [{"wo": "w1", "zone": "A", "landed_commit": "M"}], ports=ports)
    assert shared_files.glob(team.dir / "reviews", "*.json") == []
    assert not shared_files.exists(team.dir / "features")
    team.notify.assert_not_called()


def test_owners_excludes_guard_and_perkins_from_default_and_configuration(shared_files):
    team, _ = review_case(shared_files)
    assert features.owners(team) == ["Nagatha"]
    team.cfg["review_after"] = {"owners": ["Kong", "Nagatha", "unknown", "Perkins"]}
    assert features.owners(team) == ["Nagatha"]


@pytest.mark.parametrize("record,messages,expected", [
    pytest.param({"wo": "docs-x"}, ["Made-By: ccdan land"], None, id="no-maker"),
    pytest.param({"made_by": "ccdan land"}, ["change"], None, id="no-trailer"),
    pytest.param({"made_by": "ccdan land"}, ["Made-By: ccdan land", "change"], None, id="missing-trailer"),
    pytest.param({"made_by": "ccdan land"}, ["change\n\nMade-By: ccdan land"], "made by ccdan land", id="new-record-new-trailer"),
    pytest.param({"made_by": "codeteam-land"}, ["change\n\nMade-By: ccdan land"], "made by ccdan land", id="old-record-new-trailer"),
    pytest.param({"made_by": "ccdan land"}, ["change\n\nMade-By: codeteam-land"], "made by ccdan land", id="new-record-old-trailer"),
    pytest.param({"made_by": "codeteam-land"}, ["change\n\nMade-By: codeteam-land"], "made by ccdan land", id="old-record-old-trailer"),
    pytest.param({"made_by": "ccdan land"}, ["Made-By: codeteam-land doc-fix"], None, id="doc-fix-not-tool-trailer"),
])
def test_pure_tool_made_reason_requires_record_and_every_trailer(shared_files, record, messages, expected):
    _, ports = review_case(shared_files)
    assert requests.tool_made_reason(record, messages, ports=ports) == expected


def test_landing_record_carries_base_and_landed_at(shared_files):
    team, ports = review_case(shared_files)
    ports.entry_members = lambda e: [(e['wo'], e['tip'])]
    ports.keep_stage2_records = lambda folder, wo, records: records
    ports.git = Mock()
    ports.now = lambda: "landed-time"
    entry = {"wo": "w1", "tip": "tip", "base": "base", "zones": ["A"]}
    records = {"w1": {"wo": "w1", "zone": "A"}}
    team.save_wo(records["w1"])
    with patch.object(bookkeeping, "cleanup_landing"):
        bookkeeping.record_landing_members(team, entry, "old", records, [("w1", "merge")], False, ports=ports)
    landed = json.loads(shared_files.read_text(team.dir / "wo" / "w1.landed.json"))
    assert landed["landed_base"] == "base"
    assert landed["landed_at"] == "landed-time"


def started_rounds():
    return [
        ({"feature": "alpha-security"}, {"n": 1, "reviewed": {}}, [
            {"wo": "a", "zone": "A", "hash": "ha", "time": "t", "review": "before"}]),
        ({"feature": "beta-ordinary"}, {"n": 1, "reviewed": {}}, [
            {"wo": "b", "zone": "A", "hash": "hb", "time": "t", "review": "before"}]),
        ({"feature": "gamma-security"}, {"n": 1, "reviewed": {}}, [
            {"wo": "c", "zone": "A", "hash": "hc", "time": "t", "review": "before"}]),
    ]


def test_notify_owners_sends_perkins_no_feature_round(shared_files):
    for paths in (["auth/*"], None):
        team, _ = review_case(shared_files)
        if paths:
            team.cfg["security_paths"] = paths
        features.notify_owners(team, started_rounds())
        calls = [c.args[:2] for c in team.notify.call_args_list]
        assert calls == [("Nagatha", "REQUEST")], f"security_paths {paths}: unexpected notifications: {calls}"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, bookkeeping, 'git', 'now')
    isolate(monkeypatch, features, 'now')
    isolate(monkeypatch, requests, 'now')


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
