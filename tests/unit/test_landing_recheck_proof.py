# codechi:test zit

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
