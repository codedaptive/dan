import pytest


@pytest.mark.parametrize(
    "value, expected",
    [(None, 8.0), ("", 8.0), ("  ", 8.0), ("2.5", 2.5), (" 3 ", 3.0), ("abc", ValueError)],
)
def test_env_seconds(monkeypatch, value, expected):
    from buildq.slot.env_seconds import env_seconds

    monkeypatch.delenv("SLOT_TEST_SECONDS", raising=False)
    if value is not None:
        monkeypatch.setenv("SLOT_TEST_SECONDS", value)
    if expected is ValueError:
        with pytest.raises(ValueError):
            env_seconds("SLOT_TEST_SECONDS", 8)
    else:
        result = env_seconds("SLOT_TEST_SECONDS", 8)
        assert isinstance(result, float)
        assert result == expected
