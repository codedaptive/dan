import pytest

import dan.zone.cmd_env_names as cmd_env_names


@pytest.mark.parametrize("names, expected", [
    pytest.param(["CODETEAM_ZONE", "CODETEAM_OWNS"],
                 "CODETEAM_ZONE=CCDAN_ZONE CODETEAM_OWNS=CCDAN_OWNS\n", id="two-in-order"),
    pytest.param(["CODETEAM_TEST_GROUP"], "CODETEAM_TEST_GROUP=CCDAN_TEST_GROUP\n", id="single"),
])
def test_cmd_env_names(names, expected, monkeypatch, capsys, zone_ports):
    monkeypatch.setattr(cmd_env_names, "env_name", lambda name: name.replace("CODETEAM_", "CCDAN_", 1))
    assert cmd_env_names.cmd_env_names(names, ports=zone_ports) == 0
    assert capsys.readouterr().out == expected
