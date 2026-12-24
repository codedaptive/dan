# codechi:test zit
"""Finding reports are associated with a published change."""

import contextlib
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.findings.store as subject
import pytest
from dan.landing.review import routing
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def unit(ports, tmp_path, monkeypatch):
    ports.session = "Reviewer"
    monkeypatch.setattr(
        subject,
        "published_change",
        Mock(return_value={"change_id": "fullchangeid123", "commit": "commit123456789"}),
        raising=False,
    )
    monkeypatch.setattr(ports, "now", lambda: "now")
    monkeypatch.setattr(ports, "FindingsLock", lambda team: contextlib.nullcontext())
    items = []
    monkeypatch.setattr(ports, "load_findings", lambda team, feature: list(items))
    monkeypatch.setattr(ports, "save_findings", lambda team, feature, value: items.__setitem__(slice(None), value))
    monkeypatch.setattr(
        ports, "zone_coordinator", lambda team, zone: "Orchestrator" if zone == "orc" else "Coord-" + zone
    )
    monkeypatch.setattr(ports, "agree_finding", Mock())
    team = SimpleNamespace(
        v55=True,
        dir=tmp_path,
        zones={"app": []},
        manifest="team.toml",
        notify=Mock(),
        m={},
        c=lambda key, default: default,
    )
    args = SimpleNamespace(
        feature="full",
        wo=None,
        same_as=None,
        zone="app",
        where="a.py:3",
        severity=2,
        kind="spec",
        what="broken",
        belongs="app",
    )
    return SimpleNamespace(team=team, args=args, items=items)


def filed(number, kind="spec"):
    """The finding row cmd_finding files for the fixture's arguments, numbered number."""
    return {
        "id": f"fullchangeid123#{number}",
        "time": "now",
        "by": "Reviewer",
        "also": [],
        "feature": "fullchangeid123",
        "change_id": "fullchangeid123",
        "commit": "commit123456789",
        "wos": [],
        "zone": "app",
        "where": "a.py:3",
        "severity": 2,
        "kind": kind,
        "what": "broken",
        "belongs": "app",
        "state": "open",
        "fixed_by": None,
        "closed": None,
        "reason": None,
    }


@pytest.mark.parametrize(
    "change, token",
    [
        pytest.param(
            lambda u: setattr(subject.published_change, "return_value", None),
            "not a published change",
            id="unknown-change",
        ),
        pytest.param(lambda u: setattr(u.args, "wo", ["W1"]), "not work orders", id="work-order"),
        *[
            pytest.param(lambda u, field=field: setattr(u.args, field, None), "--" + field, id="missing-" + field)
            for field in ("zone", "where", "severity", "kind", "what")
        ],
        pytest.param(lambda u: setattr(u.args, "zone", "nowhere"), "unknown zone nowhere", id="unknown-zone"),
    ],
)
def test_refusal_dies_and_files_nothing(ports, unit, capsys, change, token):
    change(unit)
    with pytest.raises(SystemExit):
        subject.change_finding(ports, unit.team, unit.args)
    assert token in capsys.readouterr().err
    assert unit.items == []
    unit.team.notify.assert_not_called()


def test_record_and_sequential_ids(ports, unit):
    subject.change_finding(ports, unit.team, unit.args)
    subject.change_finding(ports, unit.team, unit.args)
    assert unit.items == [filed(1), filed(2)]


def test_request_goes_to_zone_coordinator_with_fix_forward(ports, unit):
    unit.args.zone = "orc"
    subject.change_finding(ports, unit.team, unit.args)
    recipient, kind, text = unit.team.notify.call_args.args
    assert (recipient, kind) == ("Orchestrator", "REQUEST")
    assert "FIX-FORWARD fullchangeid123#1" in text
    assert "squash orc --fixes fullchangeid123#1" in text


def test_same_as_uses_full_change_id(ports, unit):
    unit.args.same_as = "fullchangeid123#1"
    subject.change_finding(ports, unit.team, unit.args)
    ports.agree_finding.assert_called_once_with(unit.team, "fullchangeid123", "fullchangeid123#1", "Reviewer")


def test_security_change_routes_through_fix_forward(ports, unit, monkeypatch):
    route = Mock()
    monkeypatch.setattr(routing, "security_fix_forward", lambda deps, *args: route(*args), raising=False)
    unit.args.kind = "security"
    subject.change_finding(ports, unit.team, unit.args)
    assert len(unit.items) == 1
    assert (unit.items[0]["kind"], unit.items[0]["state"]) == ("security", "open")
    route.assert_called_once_with(
        unit.team,
        filed(1, "security"),
        "change fullchangeid123 at commit123456",
        "codeteam-land team.toml squash app --fixes fullchangeid123#1",
    )
    unit.team.notify.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'FindingsLock', 'agree_finding', 'finding_receipt', 'load_findings', 'now', 'require_v55', 'save_findings')
