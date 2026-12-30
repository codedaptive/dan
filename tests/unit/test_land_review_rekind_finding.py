# codechi:test zit
"""Rekind open findings and route them as newly filed findings."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.findings.store as subject
import pytest
from dan.adapters.files import LocalFiles
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.landing_jobs import isolate
from landing_cases import review_ports  # noqa: F401


@pytest.mark.parametrize(
    "old_kind, new_kind, severity, zone, changed, group_open",
    [
        pytest.param("spec", "security", None, None, True, False, id="spec-to-security"),
        pytest.param("comment", "other", None, None, True, False, id="comment-to-code"),
        pytest.param("spec", "comment", None, None, True, False, id="code-to-new-docs-group"),
        pytest.param("spec", "comment", None, None, True, True, id="code-to-open-docs-group"),
        pytest.param("spec", "spec", 1, None, True, False, id="severity-change"),
        pytest.param("spec", "spec", None, "other", True, False, id="zone-change"),
        pytest.param("spec", "spec", None, None, False, False, id="no-change"),
    ],
)
def test_rekind_finding(ports, tmp_path, monkeypatch, old_kind, new_kind, severity, zone, changed, group_open):
    ports.session = "Reviewer"
    monkeypatch.setattr(
        subject, "published_change", Mock(return_value={"change_id": "fullchangeid123", "commit": "commit123456789"})
    )
    monkeypatch.setattr(ports, "now", lambda: "now")
    monkeypatch.setattr(ports, "zone_coordinator", lambda team, zone: "Coord-" + zone)
    team = SimpleNamespace(
        v55=True,
        dir=tmp_path,
        zones={"app": [], "other": []},
        manifest="team.toml",
        notify=Mock(),
        m={"assistants": [{"name": "Designer-Dan", "role": "designer"}]},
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
    if group_open:
        ports.files.ensure_folder(batch.parent)
        ports.files.write_text(folder / "other.json", json.dumps([{"id": "other#1", "state": "open"}]))
        ports.files.write_text(batch, json.dumps({"zone": "app", "fixes": ["other#1"]}))
    team.notify.reset_mock()

    subject.rekind_finding(ports, team, SimpleNamespace(id=fid, kind=new_kind, severity=severity, zone=zone))

    (row,) = json.loads(ports.files.read_text((tmp_path / "findings" / "fullchangeid123.json")))
    assert (row["id"], row["kind"], row["state"], row["severity"], row["zone"]) == (
        fid, new_kind, "open", severity or 2, zone or "app")
    if old_kind == "comment":
        assert fid not in json.loads(ports.files.read_text(batch))["fixes"]
    if new_kind == "comment":
        assert json.loads(ports.files.read_text(batch))["fixes"] == (["other#1", fid] if group_open else [fid])
    calls = team.notify.call_args_list
    if not changed or group_open:
        assert not calls
        return
    designer = [call.args[2] for call in calls if call.args[:2] == ("Designer-Dan", "NOTE")]
    assert len(designer) == 1 and designer[0].startswith(f"FIX-FORWARD {fid}")
    assert new_kind in designer[0]
    assert sorted(call.args[:2] for call in calls) == (
        [("Designer-Dan", "NOTE"), ("orc", "NOTE")] if new_kind == "security" else [("Designer-Dan", "NOTE")])


@pytest.mark.parametrize(
    "operation, record, other_name, expected",
    [
        pytest.param("rekind", '{"zone":"app","day":"2026-12-20"}\n', "other.json", None, id="rekind-no-fixes"),
        pytest.param("rekind", '{"zone":"app","day":"2026-12-20"}\n', "aaa.json", None, id="rekind-no-fixes-first"),
        pytest.param("rekind", '{"zone":"app","fixes":null}\n', "other.json", None, id="rekind-fixes-null"),
        pytest.param("rekind", '{"zone":"app","fixes":null}\n', "aaa.json", None, id="rekind-fixes-null-first"),
        pytest.param("join", '{"zone":"app","day":"2026-12-20"}\n', None,
                     {"zone": "app", "fixes": ["fullchangeid123#1"]}, id="join-no-fixes"),
        pytest.param("join", '{"zone":"app","fixes":null}\n', None,
                     {"zone": "app", "fixes": ["fullchangeid123#1"]}, id="join-fixes-null"),
    ],
)
def test_finding_with_record_without_fixes(ports, tmp_path, operation, record, other_name, expected):
    ports.files = LocalFiles()
    ports.session = "Reviewer"
    team = SimpleNamespace(
        v55=True, dir=tmp_path, zones={"app": []}, manifest="team.toml",
        notify=Mock(), m={"assistants": [{"name": "Designer-Dan", "role": "designer"}]},
        c=lambda key, default: default,
    )
    args = SimpleNamespace(
        feature="full", wo=None, same_as=None, zone="app", where="a.py:3",
        severity=2, kind="comment", what="broken", belongs="app",
    )
    (tmp_path / PUBLISHED_FILE).write_text(
        '{"change_id":"fullchangeid123","commit":"commit123456789"}\n'
    )
    batch = tmp_path / "fix-forward" / "docs-app.json"
    batch.parent.mkdir()
    if operation == "rekind":
        subject.change_finding(ports, team, args)
        batch.write_text('{"zone":"app","fixes":["fullchangeid123#1","other#1"]}\n')
        other = batch.parent / other_name
        other.write_text(record)
        team.notify.reset_mock()
        subject.rekind_finding(
            ports, team, SimpleNamespace(id="fullchangeid123#1", kind="other", severity=None, zone=None)
        )
        assert json.loads(batch.read_text())["fixes"] == ["other#1"]
        assert other.read_bytes() == record.encode()
    else:
        batch.write_text(record)
        subject.change_finding(ports, team, args)
        assert json.loads(batch.read_text()) == expected
        team.notify.assert_called_once()
        assert team.notify.call_args.args[:2] == ("Designer-Dan", "NOTE")


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch, request):
    if request.node.originalname != "test_finding_with_record_without_fixes":
        isolate(monkeypatch, subject, 'FindingsLock', 'agree_finding', 'finding_receipt', 'load_findings', 'now', 'require_v55', 'save_findings')
