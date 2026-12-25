import subprocess

import pytest

from dan.contracts.program.hc_session_guard import hc_session_guard
from dan.contracts.program.start_hc_core import start_hc_core
from dan.fakes.terminals import FakeTerminals


@pytest.fixture
def hc_restart(hc_core, request):
    if isinstance(hc_core, FakeTerminals):
        return hc_core.restart
    path, binary, env = request.getfixturevalue("hc_live")

    def restart():
        hc_session_guard(env)
        subprocess.run([binary, "server", "stop"], env=env, check=True, capture_output=True, timeout=30)
        start_hc_core(binary, env, path)

    return restart
