# codechi:test zut
"""Session programs use the checkout's loop capabilities."""
import pytest
from dan.program.session import runtime_ports


@pytest.mark.program
def test_land_loop_modules():
    from codeteam2 import plugin_ports

    ports = runtime_ports()
    assert ports.plugin_writer() is plugin_ports.register
    assert callable(ports.open_team)
