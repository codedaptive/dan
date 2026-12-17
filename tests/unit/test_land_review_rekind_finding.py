# codechi:test zit
"""Rekind open findings and route them as newly filed findings."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.findings.store as subject
import pytest
from dan.landing.review import routing
from dan.testing.landing_jobs import isolate
from land_review_cases import review_ports  # noqa: F401


@pytest.mark.parametrize(
    "old_kind, new_kind",
    [
        pytest.param("spec", "security", id="spec-to-security"),
        pytest.param("comment", "other", id="comment-to-code"),
    ],
)
def test_rekind_finding(ports, tmp_path, monkeypatch, old_kind, new_kind):
    ports.session = "Reviewer"
    monkeypatch.setattr(
        subject, "published_change", Mock(return_value={"change_id": "fullchangeid123", "commit": "commit123456789"})
    )
    monkeypatch.setattr(ports, "now", lambda: "now")
    monkeypatch.setattr(ports, "zone_coordinator", lambda team, zone: "Coord-" + zone)
    route = Mock()
    monkeypatch.setattr(routing, "security_fix_forward", lambda deps, *args: route(*args))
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
        kind=old_kind,
        what="broken",
        belongs="app",
    )

    folder = tmp_path / "findings"
    ports.files.ensure_folder(folder)
    ports.load_findings = lambda team, name: (
        json.loads(ports.files.read_text(folder / f"{name}.json"))
        if ports.files.exists(folder / f"{name}.json")
        else []
    )
    ports.save_findings = lambda team, name, rows: ports.files.write_text(folder / f"{name}.json", json.dumps(rows))
    subject.change_finding(ports, team, args)
    fid = "fullchangeid123#1"
    batch = tmp_path / "fix-forward" / "docs-app.json"
    if old_kind == "comment":
        assert fid in json.loads(ports.files.read_text(batch))["fixes"]
    team.notify.reset_mock()

    subject.rekind_finding(ports, team, SimpleNamespace(id=fid, kind=new_kind, severity=None, zone=None))

    (row,) = json.loads(ports.files.read_text((tmp_path / "findings" / "fullchangeid123.json")))
    assert (row["id"], row["kind"], row["state"]) == ("fullchangeid123#1", new_kind, "open")
    if new_kind == "security":
        route.assert_called_once_with(
            team,
            row,
            "change fullchangeid123 at commit123456",
            "codeteam-land team.toml squash app --fixes fullchangeid123#1",
        )
    else:
        assert fid not in json.loads(ports.files.read_text(batch))["fixes"]
        recipient, kind, text = team.notify.call_args.args
        assert (recipient, kind) == ("Coord-app", "REQUEST")
        assert "FIX-FORWARD fullchangeid123#1 |" in text
        assert "squash app --fixes fullchangeid123#1" in text


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'FindingsLock', 'agree_finding', 'finding_receipt', 'load_findings', 'now', 'require_v55', 'save_findings')
