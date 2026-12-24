# codechi:test zit
"""A failed merge names its cause, and a step that selected no check fails only for integration tests."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue import merge
from dan.testing.landing_review import review_case


@pytest.fixture
def case(shared_files):
    team, ports = review_case(shared_files)
    ports.session = "Nagatha"
    return team, ports


@pytest.mark.parametrize("files,detail", [("", "local changes"), ("src/a", "conflicts in:\nsrc/a")])
def test_merge_failure_names_conflict_or_git_refusal(case, monkeypatch, files, detail):
    _, ports = case
    monkeypatch.setattr(merge, "out", Mock(return_value=files))
    result = SimpleNamespace(stderr="local changes", stdout="")
    assert detail in merge.merge_failure("tree", result, ports=ports)


@pytest.mark.parametrize("code,text", [(8, ""), (2, "zone-test: SKIPPED (no check at this level)")])
@pytest.mark.parametrize("integration", [False, True])
def test_skipped_check_fails_only_for_integration_tests(case, code, text, integration):
    from dan.landing.landing.outcomes import step_outcome
    from dan.landing.landing.steps import no_check_judge

    team, ports = case
    test = "app/tests/integration/test_a.py"
    files = Mock(return_value=[test] if integration else ["app/tests/test_a.py"])
    ports.zone_integration_tests = lambda t, zone, paths: [path for path in paths if "/integration/" in path]
    reported = []
    judge = no_check_judge(ports, team, lambda name: "app", files, reported.append)
    for name in ("first", "second"):
        judge(dict(name=name, outcome=step_outcome(ports, code, text), tail=[]))
    files.assert_called_once()
    assert all(row["outcome"] == ("FAIL" if integration else "SKIPPED") for row in reported)
    assert all((test in " ".join(row["tail"])) == integration for row in reported)
