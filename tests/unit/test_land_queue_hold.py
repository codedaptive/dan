# codechi:test zit
"""A hold needs a reason, and a release never asks for one."""
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue.commands import cmd_land_hold


@pytest.mark.parametrize("because,release,held,released", [
    pytest.param(" quiet window ", False, ("X", "quiet window"), None, id="hold"),
    pytest.param(None, True, None, ("X",), id="release"),
    pytest.param("  ", False, None, None, id="reason-required"),
])
def test_cmd_land_hold(capsys, because, release, held, released):
    ports = SimpleNamespace(emit=print, stderr=lambda: sys.stderr, hold_squash=Mock(), release_squash=Mock())
    team, args = object(), SimpleNamespace(wo="X", because=because, release=release)
    if held or released:
        cmd_land_hold(team, args, ports=ports)
    else:
        with pytest.raises(SystemExit) as refused:
            cmd_land_hold(team, args, ports=ports)
        assert refused.value.code == 2
        error = capsys.readouterr().err
        assert "land-hold X --because" in error and "land-hold X --release" in error
    assert [call.args for call in ports.hold_squash.call_args_list] == ([(team, *held)] if held else [])
    assert [call.args for call in ports.release_squash.call_args_list] == ([(team, *released)] if released else [])
