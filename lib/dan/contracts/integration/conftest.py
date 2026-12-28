"""Compose the integration contract suites from statically imported pytest fixtures."""
# ruff: noqa: F401
import sys

import pytest

from dan.contracts.integration.program.test_hc_core import hc_core_terminals, hc_server, hc_server_live
from dan.contracts.integration.program.test_herdr_app import herdr_app
from dan.contracts.integration.program.test_hook_team import hook_team
from dan.contracts.integration.program.test_terminals import hc_opener


@pytest.fixture
def skip_linux_zombie(processes):
    def skip():
        if processes.real and sys.platform == "linux":
            pytest.skip("pid_alive cannot see a Linux zombie: _read_proc reads BSD sysctl (fix-forward)")
    return skip
