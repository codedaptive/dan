"""Landing consumes the check IDs and evidence supplied by the team's Jin jobs."""
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import validation
from dan.landing.landing import checks
from dan.landing.queue import steps, units
from dan.landing.recheck import results
from dan.testing.landing_folders import folder_case


@pytest.fixture
def case():
    ports = folder_case(find_tool=Mock(return_value=("/bin/ccjin", None)))
    team = RequestTeam(ports)
    team.m = {"lanes": [{"name": "app", "test": "lane-test"}],
              "land": {"root_files": ["jin.toml"], "skip_tests": ["app"]}}
    return team, ports


@pytest.mark.parametrize("group,level", [("integration", "zone"), ("unit", "unit")])
@pytest.mark.parametrize("ids", [[], ["one", "two"], ["app-unit"]])
def test_check_ids_supersede_lane_commands(case, group, level, ids):
    team, ports = case
    ports.zone_check_ids = Mock(return_value=ids)
    planned = checks.zone_tests(ports, team, team.repo, "app", "land", group, ["app/a.py"])
    assert planned == ([("tests app (ccjin)", "/bin/ccjin run " + " ".join(ids))] if ids else [])
    ports.zone_check_ids.assert_called_once_with(team, team.repo, "app", level)


@pytest.mark.parametrize("ids", [[], ["unit-a", "unit-b"], ValueError("bad manifest")])
def test_unit_keys_come_from_the_unit_level(case, ids):
    team, ports = case
    ports.zone_check_ids = Mock(return_value=ids, side_effect=ids if isinstance(ids, Exception) else None)
    assert units.unit_step_keys(team, team.repo, "app", ports=ports) == (ids if isinstance(ids, list) and ids else None)
    ports.zone_check_ids.assert_called_once_with(team, team.repo, "app", "unit")


@pytest.mark.parametrize("proven", [True, False])
def test_unit_proof_uses_current_jin_evidence(case, proven):
    team, ports = case
    ports.ccjin_units_proven = Mock(return_value=proven)
    assert units.current_units(team, team.repo, "app", ["app/a.py"], ports=ports) is proven
    ports.ccjin_units_proven.assert_called_once_with(team, team.repo, "app")
    assert not ports.proc.processes


@pytest.mark.parametrize("by_name", [True, False])
def test_zone_gate_requests_only_integration(case, monkeypatch, by_name):
    team, ports = case
    if by_name:
        team.m["env"] = {"CODETEAM_KINDS_BY_NAME": "1"}
    plan = Mock(return_value=[("zone", "run")])
    monkeypatch.setattr(validation, "zone_tests", plan)
    assert validation.zone_zit_steps(ports, team, team.repo, "app") == plan.return_value
    plan.assert_called_once_with(ports, team, team.repo, "app", "post", group="integration")


def test_record_and_stage_use_the_reached_zone_units(case, monkeypatch):
    team, ports = case
    files = ["app/a.py"]
    plan = Mock(return_value=[("tests app (ccjin)", "ccjin run a b")])
    monkeypatch.setattr(checks, "zone_tests", plan)
    assert units.unit_record_steps(team, team.repo, "app", files, "land", ports=ports) == plan.return_value
    plan.assert_called_once_with(ports, team, team.repo, "app", "land", files=files)
    plan.reset_mock()
    monkeypatch.setattr(steps, "zone_tests", plan)
    monkeypatch.setattr(steps, "compile_steps", Mock(return_value=[]))
    monkeypatch.setattr(steps, "reach", Mock(return_value=["app"]))
    run = Mock(return_value=True)
    monkeypatch.setattr(steps, "stage2_steps", run)
    rec = dict(tree=team.repo, files=files)
    assert steps.check_integration(team, rec, False, ports=ports) == ["app"]
    plan.assert_called_once_with(ports, team, team.repo, "app", "land", files=files)
    assert run.call_args.args[2:] == (plan.return_value, "unit")


@pytest.mark.parametrize("covered", [False, True])
def test_recheck_uses_only_covered_integration_steps(case, monkeypatch, covered):
    team, ports = case
    files = ["app/a.py"]
    compile_step = ("type check", "true")
    chosen = [("ccjin integration (app)", "ccjin run --level integration app/a.py")] if covered else []
    monkeypatch.setattr(results, "compile_steps", Mock(return_value=[compile_step, ("repo gates", "unused")]))
    ports.ccjin_g7_steps = Mock(return_value=(chosen, {}))
    assert results.recheck_steps(team, team.repo, ["app"], files, ports=ports) == ([compile_step], chosen)
    ports.ccjin_g7_steps.assert_called_once_with(team, team.repo, ["app"], files)


@pytest.mark.parametrize("outcome", [None, "PASS", "FAIL"])
def test_recheck_keeps_jin_outcome_without_second_judge(case, monkeypatch, outcome):
    team, ports = case
    name = "ccjin integration (app)"
    tests = [(name, "run")] if outcome else []
    row = dict(M="abc", wo="w", zones=["app"], overlapping=[], files=["app/a.py"])
    monkeypatch.setattr(results, "recheck_steps", Mock(return_value=([], tests)))
    monkeypatch.setattr(results, "team_env", Mock(return_value={}))
    monkeypatch.setattr(results, "keep_recheck_logs", Mock())
    run = Mock(side_effect=[[], [dict(name=name, outcome=outcome, seconds=1)] if outcome else []])
    monkeypatch.setattr(results, "step_results", run)
    result = results.recheck_result(team, team.repo, row, ports=ports)
    assert result["tests"] == ([dict(name=name, result=outcome.lower(), seconds=1)] if outcome else [])
    assert run.call_args.args[2] == tests and run.call_args.kwargs["on_result"] is None
