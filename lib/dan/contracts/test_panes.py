# codechi:test rit
"""Check observable session state through the same operations used by Dan."""
import pytest

from dan.model.errors import HerdrError, TmuxError
from dan.model.process import Result
from dan.ports.panes import Panes


def test_offline(offline: Panes):
    terminal = offline
    assert not terminal.server_running()
    terminal.notify("offline", "best effort")
    assert terminal.last_action == 0
    with pytest.raises(HerdrError):
        terminal.pane_run("missing", "true")
    assert terminal.last_action > 0


def test_layout(herdr: Panes, tmp_path):
    assert herdr.server_running() and not herdr.ensure_server()
    cwd = str(tmp_path)
    created = herdr.workspace_create(cwd, "team", {"TEST_VAR": "one"})
    ws = created["workspace"]["workspace_id"]
    assert any(w["workspace_id"] == ws and w["label"] == "team" for w in herdr.workspaces())
    herdr.tab_rename(created["tab"]["tab_id"], "lead")
    other = herdr.tab_create(ws, cwd, "lane")
    assert {"lead", "lane"} <= {t["label"] for t in herdr.tabs(ws)}
    pane = herdr.pane_split(other["root_pane"]["pane_id"], "right", cwd)["pane"]["pane_id"]
    herdr.pane_rename(pane, "writer")
    herdr.pane_run(pane, "echo hello")
    before = herdr.last_action
    herdr.pane_metadata(pane, "codeteam2", display="Writer", tokens={"mail": 2, "hold": ""})
    herdr.notify("Dan contract", "disposable session")
    herdr.notify("Dan contract", "detached", detached=True)
    assert any(p["pane_id"] == pane and p["label"] == "writer" for p in herdr.panes(ws))
    assert herdr.last_action == before
    herdr.pane_close(pane)
    assert pane not in [p["pane_id"] for p in herdr.panes()]
    herdr.workspace_close(ws)
    assert ws not in [w["workspace_id"] for w in herdr.workspaces()]
    assert all(p["workspace_id"] != ws for p in herdr.panes())


def test_pane_move(herdr: Panes, tmp_path):
    cwd = str(tmp_path)
    created = herdr.workspace_create(cwd, "team")
    ws = created["workspace"]["workspace_id"]
    target = created["tab"]["tab_id"]
    other = herdr.tab_create(ws, cwd, "lane")
    source = other["tab"]["tab_id"]
    root = other["root_pane"]["pane_id"]
    split = herdr.pane_split(root, "right", cwd)["pane"]["pane_id"]
    for pane, source_remains in ((split, True), (root, False)):
        before = herdr.last_action
        moved = herdr.pane_move(pane, target)
        assert herdr.last_action > before
        assert moved["pane"]["pane_id"] == pane
        assert moved["pane"]["tab_id"] == target
        if source_remains:
            assert "closed_tab_id" not in moved
        else:
            assert moved["closed_tab_id"] == source
        assert any(p["pane_id"] == pane and p["tab_id"] == target for p in herdr.panes(ws))
        assert (source in {tab["tab_id"] for tab in herdr.tabs(ws)}) == source_remains
    for pane, tab, code in (("missing-pane", target, "pane_not_found"),
                            (root, "missing-tab", "tab_not_found")):
        with pytest.raises(HerdrError) as failure:
            herdr.pane_move(pane, tab)
        assert failure.value.code == code


def test_missing_agent(herdr):
    before = herdr.last_action
    with pytest.raises(HerdrError) as missing:
        herdr.agent_get("missing-agent")
    assert missing.value.code == "agent_not_found"
    assert herdr.last_action == before
    for operation in (herdr.agent_identity, herdr.agent_process, herdr.agent_read, herdr.agent_screen):
        with pytest.raises(HerdrError):
            operation("missing-agent")
    with pytest.raises(HerdrError):
        herdr.agent_send_keys("missing-agent", "enter")
    with pytest.raises(HerdrError):
        herdr.agent_prompt("missing-agent", "refused")
    with pytest.raises(HerdrError):
        herdr.agent_type("missing-agent", "refused")
    assert herdr.last_action > before


def test_agent_input(agent):
    herdr, pane = agent
    herdr.agent_rename(pane, "writer")
    assert herdr.agent_get("writer")["pane_id"] == pane
    assert any(a["name"] == "writer" for a in herdr.agents())
    process = herdr.agent_process(pane)
    assert process["pid"] and isinstance(process["argv"], list)
    assert herdr.agent_identity("writer") == {"pid": process["pid"], "birth": process["birth"]}
    herdr.agent_prompt("writer", "hello")
    herdr.agent_send_keys(pane, "a", "enter")
    herdr.agent_type(pane, "typed")
    herdr.agent_type("writer", " on")
    before = herdr.last_action
    assert "hello" in herdr.agent_read("writer")
    assert "a" in herdr.agent_screen(pane)
    assert "typed on" in herdr.agent_screen(pane)
    assert herdr.last_action == before


def test_tmux_windows(windows):
    terminal, script, read = windows
    assert terminal.live_tabs() == {}
    assert terminal.start_window("test", "first", script) is None
    terminal.start_window("test", "second|name", script)
    tabs = terminal.live_tabs()
    assert set(tabs) == {"first", "second|name"} and not terminal.window_attached("test")
    pane, pid = terminal.window_pane(tabs["second|name"])
    assert pane.startswith("%") and pid > 0
    terminal.type_line(pane, "Space Enter")
    terminal.type_line(pane, "")
    assert read() == ["Space Enter", ""]
    with pytest.raises(TmuxError):
        terminal.window_pane("=unknown:99")
    with pytest.raises(TmuxError):
        terminal.type_line("=unknown:99", "")


def test_cannot_start(no_launcher):
    with pytest.raises(HerdrError) as error:
        no_launcher.ensure_server()
    assert error.value.code == "server_start" and not no_launcher.server_running()


def test_start_server(cold_session):
    assert not cold_session.server_running()
    assert cold_session.ensure_server()
    assert cold_session.server_running()
    assert not cold_session.ensure_server()


def test_live_tabs(listed_windows: Panes):
    assert listed_windows.live_tabs() == {"first": "=team:0", "second|name": "=team:1"}


def test_herdr_environment_and_input(herdr_command):
    panes, command, env = herdr_command
    command.return_value = Result(0, b"first\r\nsecond\r")
    for value in ("before", "after"):
        env["PATH"] = value
        assert panes.agent_read("seat") == "first\nsecond\n"
        assert command.call_args.kwargs["stdin"] is None
        assert command.call_args.kwargs["env"] == {"PATH": value, "HERDR_SESSION": "mine"}
    assert env["HERDR_SESSION"] == "other" and env["HERDR_SOCKET_PATH"] == "/other/socket"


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
        assert panes.agent_type("seat", "hello world") is None
    assert [c.args[0] for c in command.call_args_list] == [
        ["herdr", "agent", "get", "seat"],
        ["herdr", "pane", "send-text", "w1:p1", "hello world"],
    ]


@pytest.mark.parametrize("answer", [Result(0, b"\xff"), Result(0, b'{"agents":[]}', b"\xff")])
def test_herdr_strict_decoding(herdr_command, answer):
    panes, command, _ = herdr_command
    command.return_value = answer
    for read in (panes.agents, panes.server_running, lambda: panes.agent_read("seat")):
        with pytest.raises(UnicodeDecodeError):
            read()


@pytest.mark.parametrize("key", ["pane_id", "process_info"])
def test_malformed_identity(herdr_command, key):
    panes, command, _ = herdr_command
    for read in (panes.agent_identity, panes.agent_process):
        agent = Result(0, b'{"agent":{"pane_id":"p"}}')
        empty = Result(0, b"{}")
        command.side_effect = [agent, empty] if key == "process_info" else [empty]
        with pytest.raises(KeyError) as failure:
            read("seat")
        assert failure.value.args == (key,)


def test_plugin_inherits_socket(plugin_command):
    panes, command, env = plugin_command
    command.return_value = Result(1, b'{"result":{"panes":[{"pane_id":"p"}]}}\n{broken')
    assert panes.panes() == [{"pane_id": "p"}]
    command.assert_called_once_with(["herdr", "pane", "list"], stdin=None)
    command.return_value = Result(1, b'{"error":{"code":"offline"}}')
    assert panes.workspaces() == []
    panes.notify("title", "text")
    command.assert_called_with(["herdr", "notification", "show", "title", "--body", "text"], stdin=None)
    assert env["HERDR_SOCKET_PATH"] == "/other/socket"


@pytest.mark.parametrize("state", ["agent", "unlisted", "shell", "missing"])
def test_foreground_agent(foreground, state):
    panes, leader = foreground(state)
    before = panes.last_action
    identity = ({"pid": leader, "birth": "123.000000"} if state in ("agent", "unlisted")
                else {"pid": None, "birth": None})
    assert panes.agent_identity("test") == identity
    argv = ["claude", "--resume", "s"] if state == "agent" else []
    assert panes.agent_process("test") == {**identity, "argv": argv}
    assert panes.last_action == before
