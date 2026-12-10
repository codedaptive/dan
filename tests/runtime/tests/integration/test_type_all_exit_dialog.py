"""Pin codeteam-type-all on Claude's exit dialog: Esc when it is live and the loop has no stop in hand, no Esc when it
is only quoted or the loop's stop record (pending, or forced) owns it; and pin the identity check before every line and
Esc it sends: nothing is sent to a session whose herdr pid and birth differ from the recorded identity, or that has none."""

from unittest.mock import call

import pytest


LIVE_DIALOG = (
    "Background work is running\n"
    "❯ 1. Exit and stop tasks\n"
    "  2. Move to background and exit\n"
    "  3. Stay\n"
    "Enter to select · Esc to cancel\n"
)
EMPTY_PROMPT = "────────────────────────────────────────\n❯ \n────────────────────────────────────────\n"
COMMAND = "/mcp reconnect codegraph"
IDENTITY = {"pid": 4242, "birth": "1765000000.000001"}


@pytest.mark.parametrize(
    ("statuses", "screens", "state", "extra_argv", "expected_calls", "printed"),
    [
        (
            ["idle"],
            ["The previous screen said Background work is running.\n"
             "It offered 1. Exit and stop tasks.\n" + EMPTY_PROMPT],
            {"session-1": {"identity": IDENTITY}}, ["--wait", "0"],
            [call.agent_prompt("agent-1", COMMAND)], None,
        ),
        (
            ["blocked"], [LIVE_DIALOG], {}, ["--wait", "0", "--dry-run"],
            [], "would press Esc",
        ),
        (
            ["blocked", "idle"], [LIVE_DIALOG, EMPTY_PROMPT],
            {"session-1": {"identity": IDENTITY}}, ["--wait", "1"],
            [call.agent_send_keys("agent-1", "esc"), call.agent_prompt("agent-1", COMMAND)], None,
        ),
        (
            ["blocked"], [LIVE_DIALOG],
            {"session-1": {"stopping_at": 1, "exit_confirmed": False, "stop_reason": "sleep"}},
            ["--wait", "0"], [], None,
        ),
        (
            ["blocked"], [LIVE_DIALOG],
            {"session-1": {"stopping_at": 1, "exit_confirmed": True, "stop_reason": "asked"}},
            ["--wait", "0"], [], None,
        ),
        (
            ["blocked"], [LIVE_DIALOG],
            {"session-1": {"stopping_at": 1, "exit_confirmed": True, "stop_reason": "sleep", "identity": IDENTITY}},
            ["--wait", "0"], [call.agent_send_keys("agent-1", "esc")], None,
        ),
    ],
    ids=["quoted in conversation", "dry run", "typed on a later pass", "loop's pending stop",
         "loop's forced stop", "stop record left behind"],
)
def test_type_all_exit_dialog(type_all_run, capsys, statuses, screens, state, extra_argv, expected_calls, printed):
    herdr = type_all_run(statuses, screens, state, extra_argv, COMMAND, identity=IDENTITY)

    assert [c for c in herdr.mock_calls if c[0] != "agent_identity"] == expected_calls
    if "--dry-run" in extra_argv:
        herdr.agent_identity.assert_not_called()
    if printed is not None:
        assert printed in capsys.readouterr().out


@pytest.mark.parametrize("status,screen", [
    pytest.param("idle", EMPTY_PROMPT, id="prompt"),
    pytest.param("blocked", LIVE_DIALOG, id="exit-dialog"),
])
@pytest.mark.parametrize("record,identity,error,expected", [
    pytest.param({"identity": IDENTITY}, {"pid": 5151, "birth": "1765000000.000001"},
                 False, "unknown owner: 5151", id="pid-mismatch"),
    pytest.param({"identity": IDENTITY}, {"pid": 4242, "birth": "1765000000.000002"},
                 False, "unknown owner: 4242", id="birth-mismatch"),
    pytest.param({}, IDENTITY, False, "unknown owner: 4242", id="no-identity"),
    pytest.param({"identity": IDENTITY}, None, True, "unknown owner: ?", id="herdr-error"),
])
def test_type_all_owner_check(type_all_run, type_all_module, capsys, status, screen,
                              record, identity, error, expected):
    herdr = type_all_run([status], [screen], {"session-1": record}, ["--wait", "0"], COMMAND,
                         identity=identity,
                         identity_error=type_all_module.HerdrError("identity-error", "identity unavailable") if error else None)
    sends = [c for c in herdr.mock_calls if c[0] in ("agent_prompt", "agent_send_keys")]
    assert sends == []
    herdr.agent_identity.assert_called_once_with("agent-1")
    output = capsys.readouterr().out
    assert any("session-1" in line and expected in line for line in output.splitlines())
    if error:
        assert "identity unavailable" in output


@pytest.mark.parametrize("record,identity,error,expected", [
    pytest.param({"identity": IDENTITY}, IDENTITY, False,
                 "would type into t1/session-1", id="match"),
    pytest.param({"identity": IDENTITY}, {"pid": 5151, "birth": "1765000000.000001"}, False,
                 "would not type into t1/session-1: unknown owner: 5151", id="pid-mismatch"),
    pytest.param({"identity": IDENTITY}, {"pid": 4242, "birth": "1765000000.000002"}, False,
                 "would not type into t1/session-1: unknown owner: 4242", id="birth-mismatch"),
    pytest.param({}, IDENTITY, False,
                 "would not type into t1/session-1: unknown owner: 4242", id="no-identity"),
    pytest.param({"identity": IDENTITY}, {"pid": None, "birth": None}, False,
                 "would not type into t1/session-1: unknown owner: ?", id="no-pid"),
    pytest.param({"identity": IDENTITY}, None, True,
                 "would not type into t1/session-1: unknown owner: ?", id="herdr-error"),
])
def test_type_all_dry_run_owner_check(type_all_run, type_all_module, capsys, record, identity, error, expected):
    herdr = type_all_run(["idle"], [EMPTY_PROMPT], {"session-1": record},
                         ["--wait", "0", "--dry-run"], COMMAND, identity=identity,
                         identity_error=type_all_module.HerdrError("identity-error", "identity unavailable") if error else None)
    output = capsys.readouterr().out
    assert expected in output.splitlines()
    assert "nothing sent" not in output
    if expected.startswith("would not type"):
        assert "would type into t1/session-1" not in output.splitlines()
    else:
        assert "would not type" not in output
    herdr.agent_prompt.assert_not_called()
    herdr.agent_send_keys.assert_not_called()
    herdr.agent_identity.assert_called_once_with("agent-1")
