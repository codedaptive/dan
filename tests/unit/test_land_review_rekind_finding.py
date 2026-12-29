# codechi:test zit
"""Rekind open findings and route them as newly filed findings."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.findings.store as subject
import pytest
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
    team = SimpleNamespace(
        dir=tmp_path,
        zones={"app": []},
        manifest="team.toml",
        notify=Mock(),
        m={"assistants": [{"name": "Designer", "role": "designer"}], "seats": {"orchestrator": "Orc"}},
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
    if old_kind == "comment":
        assert fid not in json.loads(ports.files.read_text(batch))["fixes"]
    notices = [call.args for call in team.notify.call_args_list]
    designer = [text for recipient, kind, text in notices if (recipient, kind) == ("Designer", "NOTE")]
    assert len(designer) == 1
    assert designer[0].startswith(f"FINDING {fid} |")
    assert all(token in designer[0] for token in (old_kind, new_kind, "app", "a.py:3", "broken"))
    assert all(kind == "NOTE" for _, kind, _ in notices)
    if new_kind == "security":
        assert len([1 for recipient, kind, _ in notices if (recipient, kind) == ("Orc", "NOTE")]) == 1


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'FindingsLock', 'agree_finding', 'finding_receipt', 'load_findings', 'now', 'require_landing', 'save_findings')
