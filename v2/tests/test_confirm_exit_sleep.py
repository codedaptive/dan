"""confirm_exit's answers to the exit dialog for stops that are not forced (it presses Stay and holds the exit while
background work runs; with no exit pending it does the same), and that it presses nothing on a halted team with no
exit pending, or on a permission prompt. The forced ("asked") answers and screen_hold's reads of the dialog are
proven for real in integration/test_loop.py (test_real_screen_hold_exit_dialog, test_real_confirm_exit)."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.scheduler import Runtime  # noqa: E402

NOW = 1_000_000.0
SESSION = SimpleNamespace(key="a", agent="agent-a", display="Coord-a")
DIALOG = """  Background work is running
  The following will stop when you exit:

  shell · Run training's zone integration tests again after…

  ❯ 1. Exit and stop tasks
    2. Move to background and exit
    3. Stay

  Enter to confirm · Esc to cancel
"""


@pytest.mark.parametrize("reason, pending, mode, halted, expected_keys, check_hold", [
    ("sleep", True, "close", False, ["3"], True),
    ("idle", True, "close", False, ["3"], True),
    ("swap", True, "close", False, ["3"], True),
    ("agents", True, "close", False, ["3"], True),
    ("sleep", False, "close", False, ["3"], False),
    ("sleep", True, "unchanged", False, ["3", "esc"], True),
    ("sleep", True, "selected", False, ["3", "enter"], True),
    ("sleep", False, "close", True, [], False),
    ("sleep", False, "permission", False, [], False),
])
def test_confirm_exit(tmp_path, reason, pending, mode, halted, expected_keys, check_hold):
    keys, logs = [], []
    screen = ["Allow this permission?" if mode == "permission" else DIALOG]

    def send(agent, key):
        keys.append(key)
        if key == "3" and mode == "close":
            screen[0] = "❯ "
        elif key == "3" and mode == "selected":
            screen[0] = DIALOG.replace("❯ 1.", "  1.").replace("  3. Stay", "❯ 3. Stay")

    herdr = SimpleNamespace(agent_read=lambda agent, lines: screen[0], agent_send_keys=send)
    team = SimpleNamespace(halted=lambda: halted, dir=tmp_path)
    rt = SimpleNamespace(herdr=herdr, team=team, log=logs.append)
    rec = {"stop_reason": reason, "stopping_at": NOW - 1 if pending else None,
           "exit_confirmed": not pending, "state_since": NOW - 120}
    with patch("codeteam2.scheduler.ts", return_value=NOW):
        Runtime.confirm_exit(rt, SESSION, {"a": rec})
    assert keys == expected_keys
    if check_hold:
        assert rec["stopping_at"] is None
        assert rec["bg_until"] == NOW + 600
        assert logs == ["exit Coord-a cancelled: background work is running; left alone for 10 min"]
        assert rec["dialog_checked"] == rec["state_since"]
    if mode == "permission":
        assert logs == []
