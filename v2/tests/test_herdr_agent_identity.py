"""Herdr agent identity through the fake transport."""
from unittest.mock import call, patch

import pytest
from codeteam2 import herdr, program
from test_herdr import launchd_case

from conftest import integration_module

pytestmark = integration_module


@pytest.mark.parametrize(
    ("pgid", "expected", "birth_calls"),
    [pytest.param(41663, {"pid": 41663, "birth": "1795887656.769301"}, [call(41663)], id="agent"),
     pytest.param(40000, {"pid": None, "birth": None}, [], id="shell")],
)
def test_agent_identity(launchd_case, pgid, expected, birth_calls):
    case = launchd_case
    client = program.open_panes("a_b")
    case.commands.process_info = {
        "foreground_process_group_id": pgid,
        "foreground_processes": [{"pid": pgid, "name": "claude", "argv": ["claude"]}],
        "pane_id": "w1:p1",
        "shell_pid": 40000,
    }
    with patch.object(program.proc, "birth", return_value="1795887656.769301") as birth:
        assert client.agent_identity("agent-one") == expected
    assert birth.call_args_list == birth_calls
    assert case.commands.calls == [[herdr.HERDR_BIN, "agent", "get", "agent-one"],
                                   [herdr.HERDR_BIN, "pane", "process-info", "--pane", "w1:p1"]]
