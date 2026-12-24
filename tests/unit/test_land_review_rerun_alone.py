# codechi:test zut
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

from types import SimpleNamespace
from unittest.mock import patch

import dan.landing.validation.reruns as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.mark.parametrize("v55", [False, True])
def test_steps_rerun_alone_uses_dedicated_log(ports, v55):
    team = SimpleNamespace(v55=v55)
    tier = {"steps": True, "suite": "validate-suite"}
    with patch.object(ports, "check_at", return_value={"result": "pass"}) as check:
        assert subject.rerun_alone(ports, team, tier, "abcdef", "a test") == "pass"
    check.assert_called_once_with(
        team, tier, "abcdef", "validation", suite="validate-suite --only 'a test'", log="abcdef.rerun-9939b05d"
    )


@pytest.mark.parametrize("v55", [False, True])
@pytest.mark.parametrize("result", ["fail", "hung"])
def test_failed_or_hung_rerun_is_returned(ports, v55, result):
    team = SimpleNamespace(v55=v55)
    with patch.object(ports, "check_at", return_value={"result": result}):
        assert (
            subject.rerun_alone(ports, team, {"steps": True, "suite": "validate-suite"}, "abcdef", "a test") == result
        )


@pytest.mark.parametrize("v55", [False, True])
def test_template_and_unrunnable_tiers(ports, v55):
    team = SimpleNamespace(v55=v55)
    tier = {"rerun": "make one TEST={test}"}
    with patch.object(ports, "check_at", return_value={"result": "toolchain"}) as check:
        assert subject.rerun_alone(ports, team, tier, "abcdef", "a test") is None
        assert check.call_args.kwargs["suite"] == "make one TEST='a test'"
        check.reset_mock()
        assert subject.rerun_alone(ports, team, {}, "abcdef", "a test") is None
        check.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'check_at', 'now', 'ssh', 'tier_host', 'validation_rows', 'validation_zone')
