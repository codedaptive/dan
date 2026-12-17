# codechi:test rit
import pytest


@pytest.mark.parametrize(
    "value, expected",
    [(None, 8.0), ("", 8.0), ("  ", 8.0), ("2.5", 2.5), (" 3 ", 3.0), ("abc", ValueError)],
)
def test_env_seconds(ports, monkeypatch, value, expected):
    from dan.timefmt.env_seconds import env_seconds

    monkeypatch.delitem(ports.env, "SLOT_TEST_SECONDS", raising=False)
    if value is not None:
        monkeypatch.setitem(ports.env, "SLOT_TEST_SECONDS", value)
    if expected is ValueError:
        with pytest.raises(ValueError):
            env_seconds("SLOT_TEST_SECONDS", 8, env=ports.env)
    else:
        result = env_seconds("SLOT_TEST_SECONDS", 8, env=ports.env)
        assert isinstance(result, float)
        assert result == expected
