# codechi:test zut
import pytest
from dan.timefmt.env_seconds import env_seconds


@pytest.mark.parametrize("value,expected", [
    pytest.param(None, 10.0, id="unset"),
    pytest.param("", 10.0, id="empty"),
    pytest.param("   ", 10.0, id="whitespace"),
    pytest.param("2.5", 2.5, id="number"),
])
def test_env_seconds(zone_ports, value, expected):
    if value is None:
        zone_ports.env.pop("TEST_SECONDS", None)
    else:
        zone_ports.env["TEST_SECONDS"] = value
    assert env_seconds("TEST_SECONDS", 10.0, env=zone_ports.env) == expected
