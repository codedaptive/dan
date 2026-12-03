import pytest

from zone_tool.env_seconds import env_seconds


@pytest.mark.parametrize("value,expected", [
    pytest.param(None, 10.0, id="unset"),
    pytest.param("", 10.0, id="empty"),
    pytest.param("   ", 10.0, id="whitespace"),
    pytest.param("2.5", 2.5, id="number"),
])
def test_env_seconds(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("TEST_SECONDS", raising=False)
    else:
        monkeypatch.setenv("TEST_SECONDS", value)
    assert env_seconds("TEST_SECONDS", 10.0) == expected
