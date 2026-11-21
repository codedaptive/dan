import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_interface_blast import interface_blast


@pytest.mark.parametrize("base,response,expected,detail,check_command", [
    pytest.param("base123", SimpleNamespace(stdout='{"seeds": []}', stderr=""), None, None, True, id="command"),
    pytest.param("base", SimpleNamespace(stdout='{"seeds": [{"name": "own"}]}', stderr=""),
                 {"seeds": [{"name": "own"}]}, None, False, id="parsed"),
    pytest.param("base", subprocess.TimeoutExpired("cg", 42), {}, "codegraph blast timed out", False, id="timeout"),
    pytest.param("base", SimpleNamespace(stdout="bad json", stderr="  no index  \n"), {}, "no index", False, id="stderr"),
    pytest.param("base", SimpleNamespace(stdout="  not json \n", stderr=""), {}, "not json", False, id="stdout"),
    pytest.param("base", SimpleNamespace(stdout="invalid", stderr="discard" + "x" * 200),
                 {}, "x" * 200, False, id="tail"),
])
def test_interface_blast(base, response, expected, detail, check_command):
    run = Mock(side_effect=response) if isinstance(response, Exception) else Mock(return_value=response)
    data, error = interface_blast("cg", "/tree", base, 42, run=run)
    if check_command:
        run.assert_called_once_with(["cg", "blast", "-b", "base123", "-f", "json", "-p", "/tree"], 42)
    else:
        assert data == expected
        if detail is None:
            assert error is None
        else:
            assert detail in error
            if not isinstance(response, Exception):
                assert "codegraph blast gave no answer" in error
                assert "(no index?)" in error
            if len(detail) == 200:
                assert "discard" not in error
