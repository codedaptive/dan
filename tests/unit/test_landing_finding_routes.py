# codechi:test zit
"""Open findings batch by zone and kind. Specification documents always get a separate order."""
import json
import shlex
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.review import filing, findings, routing
from dan.testing.landing_review import review_case


@pytest.fixture
def case(shared_files):
    team, ports = review_case(shared_files)
    ports.zone_coordinator = lambda team, zone: f"Coord-{zone}"
    ports.error = Mock()
    ports.actor = "Kong"
    ports.bin_dir = team.root / "bin"
    return team, ports


@pytest.mark.parametrize("kind,by,recipient", [
    ("comment", "Kong", None), ("comment", "Nagatha", "Kong"), ("spec", "Kong", "Coord-app"),
])
@pytest.mark.parametrize("backlog", [True, False])
def test_batch_starts_once_and_names_both_findings(case, kind, by, recipient, backlog):
    team, ports = case
    ids = []
    for index in (1, 2):
        feature = "v54-backlog-app" if backlog else f"change{index}"
        fid = f"{feature}#{index if backlog else 1}"
        ids.append(fid)
        row = dict(id=fid, state="open", kind=kind, by=by, zone="app", severity=3, belongs=None,
                   change_id=feature, commit="tip", where="app/a:3", what="broken", wo=["w"])
        path = team.dir / f"findings/{feature}.json"
        prior = json.loads(ports.files.read_text(path)) if ports.files.exists(path) else []
        ports.save_record(path, prior + [row])
        if backlog:
            filing._route_backlog_finding(team, SimpleNamespace(**row), fid, by, ports=ports)
        else:
            routing.route_finding(ports, team, row, by)
    [record] = ports.files.glob(team.dir / "fix-forward", "*.json")
    assert record.name == ("docs-app.json" if kind == "comment" else f"app-{ports.now()[:10]}.json")
    assert json.loads(ports.files.read_text(record))["fixes"] == ids
    if recipient:
        [notice] = team.notify.call_args_list
        assert notice.args[:2] == (recipient, "REQUEST")
        first = notice.args[2]
    else:
        team.notify.assert_not_called()
        first = ports.error.call_args_list[0].args[0]
    assert first.startswith(f"FIX-FORWARD {ids[0]}") and str(record) in first
    assert ("land <wo> --fixes" if backlog else "squash app --fixes") in first
    last = ports.error.call_args.args[0]
    assert ids[1] in last and str(record) in last


@pytest.mark.parametrize("where,kind,severity", [
    ("./docs/design/x.md:1", "spec", 3), ("docs/x/../design/x.md:1", "comment", 3),
    ("rules/spec.md:1", "spec", 3), ("app/x:1", "spec", 2),
])
@pytest.mark.parametrize("backlog", [False, True])
def test_individual_fix_names_the_order_and_never_batches(case, where, kind, severity, backlog):
    team, ports = case
    row = dict(id="feat#1", zone="app", kind=kind, severity=severity, where=where, what="broken", belongs=None,
               wo=["w"], change_id="feat", commit="tip")
    if backlog:
        filing._route_backlog_finding(team, SimpleNamespace(**row), "feat#1", "Kong", ports=ports)
    else:
        routing.route_finding(ports, team, row, "Kong")
    [notice] = team.notify.call_args_list
    expected = "Coordinator-app" if backlog else ports.zone_coordinator(team, "app")
    assert notice.args[:2] == (expected, "REQUEST")
    text = notice.args[2]
    assert text.startswith("FIX-FORWARD feat#1")
    assert ("land <wo> --fixes feat#1" if backlog else "squash app --fixes feat#1") in text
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
