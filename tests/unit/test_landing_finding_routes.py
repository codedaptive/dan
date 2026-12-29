# codechi:test zit
"""Open findings batch by zone and kind. Specification documents always get a separate order."""
import json
import shlex
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders.coordinators import zone_coordinator
from dan.landing.review import findings, routing
from dan.testing.landing_review import review_case


@pytest.fixture
def case(shared_files):
    team, ports = review_case(shared_files)
    team.m["assistants"].append({"name": "Designer", "role": "designer"})
    ports.zone_coordinator = zone_coordinator
    ports.error = Mock()
    ports.actor = "Kong"
    ports.bin_dir = team.root / "bin"
    return team, ports


@pytest.mark.parametrize("kind,by", [
    ("comment", "Kong"), ("comment", "Nagatha"), ("spec", "Kong"), ("spec", "Nagatha"),
])
def test_batch_starts_once_and_names_both_findings(case, kind, by):
    team, ports = case
    ids = []
    for index in (1, 2):
        feature = f"change{index}"
        fid = f"{feature}#1"
        ids.append(fid)
        row = dict(id=fid, state="open", kind=kind, by=by, zone="app", severity=3, belongs=None,
                   change_id=feature, commit="tip", where="app/a:3", what="broken", wo=["w"])
        ports.save_record(team.dir / f"findings/{feature}.json", [row])
        routing.route_finding(ports, team, row, by)
    [record] = ports.files.glob(team.dir / "fix-forward", "*.json")
    assert record.name == ("docs-app.json" if kind == "comment" else f"app-{ports.now()[:10]}.json")
    assert json.loads(ports.files.read_text(record))["fixes"] == ids
    assert len(team.notify.call_args_list) == 2
    for fid, notice in zip(ids, team.notify.call_args_list, strict=True):
        assert notice.args[:2] == ("Designer", "NOTE")
        text = notice.args[2]
        assert text.startswith(f"FINDING {fid} |")
        assert all(token in text for token in (" | zone app | ", kind, "app/a:3", "broken"))


@pytest.mark.parametrize("where,kind,severity", [
    ("./docs/design/x.md:1", "spec", 3), ("docs/x/../design/x.md:1", "comment", 3),
    ("rules/spec.md:1", "spec", 3), ("app/x:1", "spec", 2),
])
def test_individual_finding_notes_designer_and_never_batches(case, where, kind, severity):
    team, ports = case
    row = dict(id="feat#1", zone="app", kind=kind, severity=severity, where=where, what="broken", belongs=None,
               wo=["w"], change_id="feat", commit="tip")
    routing.route_finding(ports, team, row, "Kong")
    [notice] = team.notify.call_args_list
    assert notice.args[:2] == ("Designer", "NOTE")
    text = notice.args[2]
    assert text.startswith("FINDING feat#1 |")
    assert all(token in text for token in (" | zone app | ", kind, where, "broken"))
    assert not ports.files.exists(team.dir / "fix-forward")


def test_withdrawal_uses_exact_findings_and_deduplicates_message_ids(case, monkeypatch):
    team, ports = case
    team.cfg["withdraw"] = "echo withdraw {manifest} {ids} --note {note}"
    path = team.dir / "findings/X.json"
    ports.save_record(path, [dict(id=fid, state="open") for fid in ("X#1", "X#10")])
    log = team.dir / "fix-forward-sent.log"
    text = "".join(f"when | #{ids} | codeteam | REQUEST | FIX-FORWARD {fid} | zone app\n"
                   for ids, fid in [("42", "X#1"), ("43", "X#10"), ("44,45", "X#1"), ("42", "X#1"), ("1..#9", "X#1")])
    ports.files.write_text(log, text)
    spawn = Mock()
    monkeypatch.setattr(findings, "spawn", spawn)
    findings.cmd_finding_drop(team, SimpleNamespace(id="X#1", reason="withdrawn"), ports=ports)
    rows = json.loads(ports.files.read_text(path))
    assert [(r["id"], r["state"]) for r in rows] == [("X#1", "dropped"), ("X#10", "open")]
    [request] = spawn.call_args_list
    assert shlex.split(request.args[1]) == ["echo", "withdraw", str(team.manifest), "42", "44", "45",
                                           "--note", "finding X#1 dropped"]
    assert ports.files.read_text(log) == text
