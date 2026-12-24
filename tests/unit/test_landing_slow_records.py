# codechi:test zut
"""Slow reports, their repeat window and their separate record of dropped requests."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue import followups, timing
from dan.landing.review import findings, fixes
from dan.testing.landing_review import review_case


@pytest.fixture
def case(shared_files):
    team, ports = review_case(shared_files)
    team.zones = {"cli": ["bin"]}
    team.m["assistants"] = [{"name": "Designer", "role": "designer"}]
    ports.actor = "Builder"
    source = dict(wo="one", zone="cli", stage=2, commit="commit")
    flag = {"total_s": 1080, "steps": [dict(step=f"tests cli ({name})", run_s=duration, queued_s=0)
                                     for name, duration in zip(("bin", "b", "c", "omit"), (600, 300, 150, 30))]}
    return team, ports, source, flag


@pytest.mark.parametrize("age,opened", [(0, False), (24, False), (25, True)])
def test_repeat_window_uses_landed_report_and_slowest_step(case, age, opened):
    team, ports, source, flag = case
    when = "2026-11-01T00:00:00+00:00"
    first, created = followups.open_slow_followup(team, flag, source, when, [], ports=ports)
    assert created and first["id"] == "slow#1"
    assert followups.open_slow_followup(team, flag, source, when, [], ports=ports) == (first, False)
    for wo in ("report", "partner"):
        followups.close_slow_followups(team, dict(wo=wo, slow_fixes=["slow#1"]), when, ports=ports)
    team.notify.assert_called_once()
    assert team.notify.call_args.args[:2] == ("Designer", "NOTE")
    later = f"2026-11-{1 + age // 24:02}T{age % 24:02}:00:00+00:00"
    row, created = followups.open_slow_followup(team, flag, source, later, [], ports=ports)
    assert created == opened and row["id"] == ("slow#2" if opened else "slow#1")
    if not opened:
        assert row["closed_by"] == "report"
        assert row["seen_again"] == [dict(when=later, total_s=1080, **{"from": source})]


@pytest.mark.parametrize("zone,recipient", [("cli", "Coordinator-cli"), ("orc", "Orchestrator")])
def test_first_report_requests_once_and_each_observation_notifies(case, zone, recipient):
    team, ports, source, flag = case
    source["zone"] = zone
    for row in flag["steps"]:
        row["step"] = row["step"].replace("cli", zone)
    for _ in range(2):
        followups.report_slow_tests(team, flag, "one", "Stage 2", source, ports=ports)
    messages = [call.args for call in team.notify.call_args_list]
    assert [(to, kind) for to, kind, _ in messages] == [
        (recipient, "REQUEST"), ("Orchestrator", "NOTE"), ("Orchestrator", "NOTE")
    ]
    assert "already open" in messages[-1][2]
    assert all("omit" not in text and "slow#1" in text for _, _, text in messages)


def test_dropped_followup_frees_zone_and_cannot_be_fixed_or_dropped_again(case, capsys):
    team, ports, source, flag = case
    followups.open_slow_followup(team, flag, source, "now", [], ports=ports)
    args = SimpleNamespace(id="slow#1", reason="lock wait")
    findings.cmd_finding_drop(team, args, ports=ports)
    assert capsys.readouterr().out == "slow#1: dropped\n"
    path = followups.slow_tests_path(team)
    before = ports.files.read_text(path)
    row, = json.loads(before)
    assert row["state"] == "dropped" and row["reason"] == "lock wait"
    with pytest.raises(SystemExit):
        findings.cmd_finding_drop(team, args, ports=ports)
    with pytest.raises(SystemExit):
        fixes.check_fix_ids(ports, team, [args.id])
    assert ports.files.read_text(path) == before
    second, created = followups.open_slow_followup(team, flag, source, "later", [], ports=ports)
    assert created and second["id"] == "slow#2"


def test_regular_drop_withdraws_only_its_fix_request(case, monkeypatch):
    team, ports, _, _ = case
    path = team.dir / "findings/one.json"
    ports.files.write_text(path, '[{"id":"one#1","state":"open"}]')
    withdraw = Mock()
    monkeypatch.setattr(findings, "_withdraw_fix_forward", withdraw)
    findings.cmd_finding_drop(team, SimpleNamespace(id="one#1", reason="resolved"), ports=ports)
    assert json.loads(ports.files.read_text(path))[0]["state"] == "dropped"
    withdraw.assert_called_once_with(team, "one#1", ports=ports)
    assert not ports.files.exists(followups.slow_tests_path(team))


@pytest.mark.parametrize("group", ["integration", "unit", "compile"])
def test_stage_record_preserves_queue_build_and_runner_times(group):
    times = dict(queued=0, ran=1000, build=200, start=10, end=1010)
    records = ["record.json"]
    step = dict(name="tests cli (bin)", outcome="PASS", seconds=1000.01, records=records, **times)
    row, = timing.stage2_record([step], group)
    assert row == dict(step=step["name"], result="pass", seconds=1000, group=group, records=records, **times)
    assert timing.step_run_seconds(row) == 800
