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


def test_recheck_routes_live_failures_without_a_run_log(case):
    from dan.landing.recheck.results import recheck_result

    ports, team = case
    ports.jin.files["src"] = "bad"
    row = {"M": "tip", "wo": "w", "zones": ["app"], "overlapping": False}
    result = recheck_result(team, team.repo, row, ports=ports)
    assert result["tests"] == [{"name": "suite", "result": "fail", "result_id": result["result_ids"][0]}]
    assert not ports.files.exists(team.dir / "recheck-logs")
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
