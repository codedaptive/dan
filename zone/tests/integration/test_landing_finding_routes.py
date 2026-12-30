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
    ports.error = Mock()
    ports.actor = "Kong"
    ports.bin_dir = team.root / "bin"
    team.m["assistants"].append({"name": "Designer-Dan", "role": "designer"})
    return team, ports


@pytest.mark.parametrize("kind,by", [
    ("comment", "Kong"), ("comment", "Nagatha"), ("spec", "Kong"),
])
@pytest.mark.parametrize("backlog", [True, False])
def test_batch_starts_once_and_names_both_findings(case, kind, by, backlog):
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
    assert len(team.notify.call_args_list) == 1
    notice = team.notify.call_args_list[0]
    assert notice.args[:2] == ("Designer-Dan", "NOTE")
    assert notice.args[2].startswith(f"FIX-FORWARD {ids[0]}") and str(record) in notice.args[2]
    assert ids[1] not in notice.args[2]
    for fid in ids:
        path = team.dir / f"findings/{fid.rsplit('#', 1)[0]}.json"
        rows = json.loads(ports.files.read_text(path))
        for row in rows:
            row["state"] = "closed"
        ports.save_record(path, rows)
    feature = "v54-backlog-app" if backlog else "change3"
    fid = f"{feature}#{3 if backlog else 1}"
    row = dict(id=fid, state="open", kind=kind, by=by, zone="app", severity=3, belongs=None,
               change_id=feature, commit="tip", where="app/a:3", what="later", wo=["w"])
    path = team.dir / f"findings/{feature}.json"
    prior = json.loads(ports.files.read_text(path)) if ports.files.exists(path) else []
    ports.save_record(path, prior + [row])
    if backlog:
        filing._route_backlog_finding(team, SimpleNamespace(**row), fid, by, ports=ports)
    else:
        routing.route_finding(ports, team, row, by)
    assert json.loads(ports.files.read_text(record))["fixes"] == [fid]
    assert len(team.notify.call_args_list) == 2
    notice = team.notify.call_args_list[1]
    assert notice.args[:2] == ("Designer-Dan", "NOTE")
    assert notice.args[2].startswith(f"FIX-FORWARD {fid}") and str(record) in notice.args[2]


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
    assert len(team.notify.call_args_list) == 1
    notice = team.notify.call_args_list[0]
    assert notice.args[:2] == ("Designer-Dan", "NOTE")
    text = notice.args[2]
    assert text.startswith("FIX-FORWARD feat#1")
    assert f"| sev {severity} {kind} |" in text
    assert where in text
    assert not ports.files.exists(team.dir / "fix-forward")


@pytest.mark.parametrize("stage", ["backlog", "landed", "unlanded"])
def test_legacy_filing_routes_only_integration_advisories(case, stage):
    team, ports = case
    team.zones = {"app": ["app"]}
    ports.session = "Kong"
    feature = "v54-backlog-app" if stage == "backlog" else "feat"
    if stage == "backlog":
        ports.save_record(team.dir / "reviews/backlog-app.json", {"state": "pending"})
    elif stage == "landed":
        ports.save_record(team.dir / "wo/w.landed.json", {"wo": "w", "feature": "feat"})
    else:
        ports.save_record(team.dir / "reviews/w.json", {
            "wo": "w", "feature": "feat", "stage": 3, "state": "pending", "reviewers": {"Kong": "pending"}})
    args = SimpleNamespace(feature=feature, wo=[] if stage == "backlog" else ["w"], same_as=None,
                           zone="app", where="app/a:3", severity=2, kind="spec", what="broken", belongs=None)
    filing.cmd_finding(team, args, ports=ports)
    rows = json.loads(ports.files.read_text(team.dir / f"findings/{feature}.json"))
    assert [(row["id"], row["state"], row["what"]) for row in rows] == [(f"{feature}#1", "open", "broken")]
    if stage == "unlanded":
        team.notify.assert_not_called()
    else:
        team.notify.assert_called_once()
        recipient, kind, text = team.notify.call_args.args
        assert (recipient, kind) == ("Designer-Dan", "NOTE")
        assert text.startswith(f"FIX-FORWARD {feature}#1")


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
