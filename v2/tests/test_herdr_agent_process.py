"""Foreground process information through the herdr transport."""
from unittest.mock import call, patch

import pytest
from codeteam2 import herdr, program
from test_herdr import launchd_case

from conftest import integration_module

pytestmark = integration_module


@pytest.mark.parametrize("pgid, processes, expected, birth_calls", [
    pytest.param(41663, [{"pid": 1, "argv": ["other"]}, {"pid": 41663, "argv": ["claude", "--resume", "s"]}],
                 {"pid": 41663, "birth": "1795887656.769301", "argv": ["claude", "--resume", "s"]},
                 [call(41663)], id="group-leader"),
    pytest.param(41663, [{"pid": 1, "argv": ["other"]}],
                 {"pid": 41663, "birth": "1795887656.769301", "argv": []}, [call(41663)], id="no-leader"),
    pytest.param(40000, [{"pid": 40000, "argv": ["shell"]}],
                 {"pid": None, "birth": None, "argv": []}, [], id="shell"),
    pytest.param(None, [], {"pid": None, "birth": None, "argv": []}, [], id="missing-group"),
])
def test_agent_process(launchd_case, pgid, processes, expected, birth_calls):
    case = launchd_case
    client = program.open_panes("a_b")
    case.commands.process_info = {"shell_pid": 40000, "foreground_processes": processes, "pane_id": "w1:p1"}
    if pgid is not None:
        case.commands.process_info["foreground_process_group_id"] = pgid
    agent_process = client.agent_process
    with patch.object(program.proc, "birth", return_value="1795887656.769301") as birth:
        assert agent_process("agent-one") == expected
    assert birth.call_args_list == birth_calls
    assert case.commands.calls == [[herdr.HERDR_BIN, "agent", "get", "agent-one"],
                                   [herdr.HERDR_BIN, "pane", "process-info", "--pane", "w1:p1"]]
