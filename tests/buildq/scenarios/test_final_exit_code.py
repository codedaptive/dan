# codechi:test zut
import signal

import pytest

from dan.buildq.runner.final_exit_code import final_exit_code


@pytest.mark.parametrize("code, pending, expected", [
    pytest.param(0, set(), 0, id="none-pending"),
    pytest.param(0, {signal.SIGTERM}, 143, id="sigterm"),
    pytest.param(1, {signal.SIGHUP}, 129, id="sighup"),
    pytest.param(130, {signal.SIGTERM}, 130, id="existing-signal-code"),
    pytest.param(0, {signal.SIGINT, signal.SIGTERM}, 143, id="sigterm-before-sigint"),
    pytest.param(0, {signal.SIGINT, signal.SIGHUP}, 129, id="sighup-before-sigint"),
    pytest.param(0, {signal.SIGUSR1}, 0, id="unrelated-signal"),
])
def test_final_exit_code(code, pending, expected):
    assert final_exit_code(code, pending) == expected
