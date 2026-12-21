# codechi:test zit
"""Session programs use the checkout's loop capabilities."""
import pytest
from dan.program.session import runtime_ports


@pytest.mark.program
def test_land_loop_modules():
    from codeteam2 import plugin_ports
    from codeteam2.herdr import Herdr

    ports = runtime_ports()
    assert ports.plugin_writer() is plugin_ports.register
    assert isinstance(ports.open_panes("sample"), Herdr)
    assert callable(ports.open_team)
