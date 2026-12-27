# codechi:test zut
import pytest
from dan.buildq.lock_wait_seconds import lock_wait_seconds
from dan.paths.env_name import env_name


@pytest.mark.parametrize("value, expected", [(None, 1800), ("", 1800), ("nan", 1800), ("inf", 1800), ("-inf", 1800),
                                             ("x", 1800), ("5", 5)])
def test_lock_wait(ports, monkeypatch, value, expected):
    monkeypatch.delitem(ports.env, env_name("CODETEAM_BUILDQ_LOCK_WAIT"), raising=False)
    if value is not None:
        monkeypatch.setitem(ports.env, env_name("CODETEAM_BUILDQ_LOCK_WAIT"), value)
    assert lock_wait_seconds(ports.env) == expected
