# codechi:test zit
import json

import pytest
from landing_cases import case  # noqa: F401


def test_validation_suite_uses_folder_proof(case):
    from dan.landing.review.validation import cmd_validate_suite

    ports, team = case
    ports.cwd = lambda: team.repo
    with pytest.raises(SystemExit) as stop:
        cmd_validate_suite(team, None, ports=ports)
    assert stop.value.code == 0
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "rit")]


@pytest.mark.parametrize("exit_code,remaining,outcomes,expected_result,expected_tests", [
    pytest.param(3, 0, [], "unproven", [], id="refused"),
    pytest.param(5, 1, [], "unproven", [], id="remaining-exit-5"),
    pytest.param(1, 1, [("bad", "fail"), ("good", "pass")], "unproven", [], id="remaining-exit-1"),
    pytest.param(1, 0, [], "unproven", [], id="failure-without-rows"),
    pytest.param(1, 0, [("bad", "fail"), ("good", "pass")], None,
                 [{"name": "bad", "result": "fail", "result_id": "r1"},
                  {"name": "good", "result": "pass", "result_id": "r2"}], id="complete-failure"),
    pytest.param(0, 0, [("bad", "pass"), ("good", "pass")], None,
                 [{"name": "bad", "result": "pass", "result_id": "r1"},
                  {"name": "good", "result": "pass", "result_id": "r2"}], id="complete-pass"),
])
def test_recheck_routes_live_failures_without_a_run_log(case, exit_code, remaining, outcomes, expected_result, expected_tests):
    from dan.landing.recheck.results import recheck_result
    from landing_cases import ScriptedJin

    ports, team = case
    proof = {"exit": exit_code, "inventory": len(outcomes), "answered": 0, "ran": len(outcomes),
             "remaining": remaining, "refusal": None, "findings": [], "feedback": [],
             "tests": [{"test": name, "outcome": outcome, "result_id": f"r{i}", "disputed": False,
                        "answered": False} for i, (name, outcome) in enumerate(outcomes, 1)]}
    ports.jin = ScriptedJin(ports.clock, [proof, proof])
    row = {"M": "tip", "wo": "w", "zones": ["app"], "overlapping": False}
    result = recheck_result(team, team.repo, row, ports=ports)
    if expected_result is not None:
        assert result.get("result") == expected_result
    assert result["tests"] == expected_tests
    if exit_code == 3:
        assert "exit 3" in result.get("detail", "")
    assert not ports.files.exists(team.dir / "recheck-logs")
    if exit_code == 5:
        assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "rit"), ("prove", team.repo, "rit")]
    else:
        assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "rit")]


@pytest.mark.parametrize("passed", [True, False])
def test_queue_requires_proof_before_returning_empty_steps(case, monkeypatch, passed):
    from dan.landing.recheck import results

    ports, team = case
    if not passed:
        ports.jin.files["src"] = "bad"
    tip = "tip"
    monkeypatch.setattr(results, "out", lambda *_: tip)
    if passed:
        assert results.recheck_steps(team, team.repo, (), ports=ports) == ([], [])
    else:
        with pytest.raises(SystemExit) as stop:
            results.recheck_steps(team, team.repo, (), ports=ports)
        assert stop.value.code == 3
    stored = json.loads(ports.files.read_text(team.dir / "integration-results.jsonl"))
    assert stored["M"] == tip and set(stored) == {"time", "M", "result_ids"}
    assert [call[:3] for call in ports.jin.calls] == [("prove", team.repo, "rit")]
