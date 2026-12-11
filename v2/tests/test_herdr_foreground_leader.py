from types import SimpleNamespace

import pytest

from codeteam2.herdr.herdr_foreground_leader import foreground_leader


@pytest.mark.parametrize("info, expected", [
    pytest.param({"foreground_process_group_id": 41663, "shell_pid": 40000}, 41663, id="group-leader"),
    pytest.param({"foreground_process_group_id": 40000, "shell_pid": 40000}, None, id="shell-in-foreground"),
    pytest.param({"shell_pid": 40000}, None, id="missing-group-key"),
])
def test_foreground_leader(info, expected):
    calls = []

    def agent_get(target):
        calls.append(("agent_get", target))
        return {"pane_id": "w1:p1"}

    def run(*args):
        calls.append(("run", *args))
        return {"process_info": info}

    herdr = SimpleNamespace(agent_get=agent_get, run=run)
    pid, returned_info = foreground_leader(herdr, "agent-one")

    assert pid == expected
    assert returned_info is info
    assert calls == [("agent_get", "agent-one"), ("run", "pane", "process-info", "--pane", "w1:p1")]
