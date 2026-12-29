import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.panes import FakePanes
from dan.model.errors import HerdrError
from dan.model.process import Result


@pytest.mark.parametrize("reply, error", [
    pytest.param(Result(0, b"{}"), None, id="sent"),
    pytest.param(Result(1, b'{"error":{"code":"pane_not_found","message":"gone"}}'),
                 "pane_not_found", id="refused"),
])
def test_agent_type(herdr_command, reply, error):
    panes, command, _ = herdr_command
    command.side_effect = [Result(0, b'{"result":{"agent":{"pane_id":"w1:p1"}}}'), reply]
    if error:
        with pytest.raises(HerdrError) as failure:
            panes.agent_type("seat", "hello world")
        assert failure.value.code == error
    else:
        assert panes.agent_type("seat", "hello world") == "w1:p1"
    assert [c.args[0] for c in command.call_args_list] == [
        ["herdr", "agent", "get", "seat"],
        ["herdr", "pane", "send-text", "w1:p1", "hello world"],
    ]


@pytest.mark.parametrize("target,keys,kwargs,reply,group,error", [
    pytest.param("seat", ("a", "enter"), {}, Result(0, b"{}"), "agent", None, id="agent-default"),
    pytest.param("w1:p1", ("a", "enter"), {"by_pane": True}, Result(0, b"{}"), "pane", None, id="pane"),
    pytest.param("w1:p1", ("enter",), {"by_pane": True},
                 Result(1, b'{"error":{"code":"pane_not_found","message":"gone"}}'),
                 "pane", "pane_not_found", id="pane-refused"),
])
def test_agent_send_keys(herdr_command, target, keys, kwargs, reply, group, error):
    panes, command, _ = herdr_command
    command.return_value = reply
    if error:
        with pytest.raises(HerdrError) as failure:
            panes.agent_send_keys(target, *keys, **kwargs)
        assert failure.value.code == error
    else:
        panes.agent_send_keys(target, *keys, **kwargs)
    assert command.call_args.args[0] == ["herdr", group, "send-keys", target, *keys]


def test_fake_panes_input():
    panes = FakePanes(FakeClock())
    pane = panes.workspace_create("/workspace", "test")["root_pane"]["pane_id"]
    panes.attach_agent(pane, "writer")
    assert panes.agent_type("writer", "typed") == pane
    panes.agent_send_keys(pane, "b", "enter", by_pane=True)
    assert panes.agent_screen("writer") == "typedb\n"
