import subprocess

import pytest

from dan.contracts.program.hc_session_guard import hc_session_guard
from dan.contracts.program.start_hc_core import start_hc_core
from dan.fakes.terminals import FakeTerminals


@pytest.fixture
def hc_stop(hc_core, request):
    if isinstance(hc_core, FakeTerminals):
        return hc_core.stop, hc_core.restart
    path, binary, env = request.getfixturevalue("hc_live")

    def stop():
        hc_session_guard(env)
        subprocess.run([binary, "server", "stop"], env=env, check=True, capture_output=True, timeout=30)

    def start():
        start_hc_core(binary, env, path)

    return stop, start
