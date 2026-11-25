"""Pin codeteam-type-all on Claude's exit dialog: Esc when it is live and the loop has no stop in hand, no Esc when it
is only quoted or the loop's stop record (pending, or forced) owns it."""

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


@pytest.mark.parametrize(
    ("statuses", "screens", "state", "extra_argv", "expected_calls", "printed"),
    [
        (
            ["idle"],
            ["The previous screen said Background work is running.\n"
             "It offered 1. Exit and stop tasks.\n" + EMPTY_PROMPT],
            {}, ["--wait", "0"], [call.agent_prompt("agent-1", COMMAND)], None,
        ),
        (
            ["blocked"], [LIVE_DIALOG], {}, ["--wait", "0", "--dry-run"],
            [], "would press Esc",
        ),
        (
            ["blocked", "idle"], [LIVE_DIALOG, EMPTY_PROMPT], {}, ["--wait", "1"],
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
            {"session-1": {"stopping_at": 1, "exit_confirmed": True, "stop_reason": "sleep"}},
            ["--wait", "0"], [call.agent_send_keys("agent-1", "esc")], None,
        ),
    ],
    ids=["quoted in conversation", "dry run", "typed on a later pass", "loop's pending stop",
         "loop's forced stop", "stop record left behind"],
)
def test_type_all_exit_dialog(type_all_run, capsys, statuses, screens, state, extra_argv, expected_calls, printed):
    herdr = type_all_run(statuses, screens, state, extra_argv, COMMAND)

    assert herdr.mock_calls == expected_calls
    if printed is not None:
        assert printed in capsys.readouterr().out
