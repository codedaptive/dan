"""Disk floor checks use the remote shared free-space helper."""
import contextlib
import importlib
import io
import os
import shlex
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_disk_check")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="zone integration group only"
)


@pytest.mark.parametrize("values, expected, cleaned, extra", [
    pytest.param([70.0], {"free_gib": 70.0, "floor_gib": 60, "cleaned": False}, False, {}, id="above-floor"),
    pytest.param([50.0, 70.0], {"free_gib": 50.0, "floor_gib": 60, "cleaned": True, "free_after_gib": 70.0}, True, {}, id="cleaned"),
    pytest.param([50.0, 55.0], {"free_gib": 50.0, "floor_gib": 60, "cleaned": True, "free_after_gib": 55.0}, True, {},
                 id="cleaned-still-low"),
    pytest.param([None], {"error": "free space unreadable"}, False, {}, id="unreadable"),
    pytest.param([50.0, None], {"free_gib": 50.0, "floor_gib": 60, "cleaned": True,
                               "error": "free space unreadable after cleaning"}, True, {}, id="unreadable-after-clean"),
    pytest.param([70.0], {"skipped": "wsl tier: no free-space measure"}, False, {"shell": "wsl"}, id="wsl-skipped"),
])
def test_disk_check(tmp_path, values, expected, cleaned, extra):
    setup.disk_free_helper(tmp_path, values[0])
    commands = []

    def remote(args, **kwargs):
        command = args[-1]
        output = io.StringIO()
        if kwargs.get("input") is not None:
            assert command.startswith('PATH="/opt/homebrew/bin:') and " python3 - " in command
            with patch.object(sys, "argv", ["-", shlex.split(command)[-1]]), contextlib.redirect_stdout(output):
                exec(kwargs["input"], {"__name__": "__main__"})
        elif command.startswith("cd "):
            commands.append(shlex.split(command))
            setup.disk_free_helper(tmp_path, values[-1])
        return SimpleNamespace(returncode=0, stdout=output.getvalue(), stderr="")

    with patch.object(cl, "HERE", tmp_path / "bin"), patch.object(cl.subprocess, "run", side_effect=remote) as run:
        result = cl.disk_check(None, {"host": "fake", "path": "/clone", "disk_floor_gib": 60, "keep": ["keep"], **extra})
    if extra:
        run.assert_not_called()
    if "error" in expected:
        assert expected.items() <= result.items()
    else:
        assert result == expected
    assert commands == ([['cd', '/clone', '&&', 'git', 'clean', '-q', '-f', '-d', '-X',
                          '-e', '!/.codegraph', '-e', '!/keep', '--', '.']] if cleaned else [])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
