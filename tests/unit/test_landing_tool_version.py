# codechi:test zut
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.review.tool_version import tool_version
from dan.model.errors import JjError


@pytest.mark.parametrize("case,returncode,command,expected", [
    ("ccwuji-unreadable", 0, None, None),
    ("cctao-unreadable", 1, None, None),
    ("both", 0, None, "ccwuji 1.4.2, cctao 0.9.1"),
    ("check-command", 1, ["mycheck", "{base}"], "command"),
], ids=["ccwuji-unreadable", "cctao-unreadable", "both", "check-command"])
def test_tool_version(tmp_path, case, returncode, command, expected):
    wuji = SimpleNamespace(require_version=Mock(return_value=(1, 4, 2)))
    if case == "ccwuji-unreadable":
        wuji.require_version.side_effect = JjError("unreadable")
    files = SimpleNamespace(read_bytes=Mock(return_value=b"rules"), expanduser=lambda value: value)
    ports = SimpleNamespace(
        history=SimpleNamespace(wuji=wuji), files=files,
        find_tool=Mock(return_value=("slot", ("PATH", "home"))),
        run_tool=Mock(return_value=SimpleNamespace(returncode=returncode, stdout="cctao 0.9.1\n")),
    )
    team = SimpleNamespace(c={"check_command": command}.get)

    result = tool_version(ports, team, tmp_path)

    if case == "check-command":
        assert result is not None
        assert "ccwuji 1.4.2" in result
        assert "mycheck" in result and "{base}" in result
        assert "cctao" not in result
    else:
        assert result == expected
