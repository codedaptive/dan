# codechi:test rit
"""Detect live exit dialogs with either choice selected, but not quoted dialogs or a closed dialog.

confirm_exit presses Stay and holds the exit for pending non-forced stops while background work runs. With no
pending exit, or on a permission prompt, it presses nothing. The forced ("asked") answers and screen_hold's reads
are proven for real in test_loop.py (test_real_screen_hold_exit_dialog, test_real_confirm_exit)."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.scheduler.runtime import Runtime
from dan.testing import scheduler as loop

from loop_support import loop_screen, seat_run

from dan.screen.exit_dialog import exit_dialog  # noqa: E402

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


@pytest.mark.parametrize("screen, expected", [
    pytest.param(DIALOG, True, id="live-dialog"),
    pytest.param("""  Background work is running
  The following will stop when you exit:

  agent · request-lead …

    1. Exit and stop tasks
  ❯ 2. Move to background and exit
    3. Stay

  Enter to confirm · Esc to cancel
""", True, id="move-to-background-selected"),
    pytest.param("""A previous dialog looked like this:
```
Background work is running
❯ 1. Exit and stop tasks
Enter to confirm · Esc to cancel
```
That was a quote, not a live dialog.
────────────────────────────────
❯
────────────────────────────────
""", False, id="phrases-in-conversation"),
    pytest.param("❯ ", False, id="dialog-closed"),
])
def test_exit_dialog(screen, expected):
    assert exit_dialog(screen) is expected


@pytest.mark.parametrize("reason, pending, mode, halted, expected_keys, check_hold, record", [
    ("sleep", True, "close", False, ["3"], True, "address"),
    ("idle", True, "close", False, ["3"], True, "address"),
    ("swap", True, "close", False, ["3"], True, "address"),
    ("agents", True, "close", False, ["3"], True, "address"),
    pytest.param("asked", True, "unchanged", False, ["1", "enter"], False, "address", id="pending-forced"),
    pytest.param("sleep", True, "close", False, [], False, "none", id="pending-no-identity"),
    pytest.param("sleep", True, "close", False, [], False, "identity-only", id="identity-no-address"),
    pytest.param("sleep", False, "close", False, [], False, "address", id="no-pending"),
    pytest.param("sleep", False, "close", False, [], False, "confirmed", id="already-confirmed"),
    ("sleep", True, "unchanged", False, ["3", "esc"], True, "address"),
    ("sleep", True, "selected", False, ["3", "enter"], True, "address"),
    ("sleep", False, "close", True, [], False, "none"),
    ("sleep", False, "permission", False, [], False, "none"),
])
def test_confirm_exit(tmp_path, reason, pending, mode, halted, expected_keys, check_hold, record):
    keys, logs = [], []
    screen = ["Allow this permission?" if mode == "permission" else DIALOG]

    def send(agent, key):
        keys.append(key)
        if key == "3" and mode == "close":
            screen[0] = "❯ "
        elif key == "3" and mode == "selected":
            screen[0] = DIALOG.replace("❯ 1.", "  1.").replace("  3. Stay", "❯ 3. Stay")

    herdr = SimpleNamespace(agent_read=lambda agent, lines: screen[0], agent_send_keys=send,
                            agent_identity=lambda agent: {"pid": 4100, "birth": 1000.0})
    team = SimpleNamespace(halted=lambda: halted, dir=tmp_path)
    rt = SimpleNamespace(herdr=herdr, team=team, log=logs.append)
    rec = {"stop_reason": reason, "stopping_at": NOW - 1 if pending else None,
           "exit_confirmed": not pending, "state_since": NOW - 120,
           "clean_on_exit": True, "seat_resume": "a"}
    if record in ("address", "confirmed"):
        rec.update(seat_run("terminal-a"))
    if record == "identity-only":
        rec["identity"] = {"pid": 4100, "birth": 1000.0}
    if record == "confirmed":
        rec["stopping_at"] = NOW - 1
    rt.clock = loop.clock
    rt.ports = loop_screen()
    rt.files = loop.files
    with patch.object(loop.clock, "now", return_value=NOW):
        Runtime.confirm_exit(rt, SESSION, {"a": rec})
    assert keys == expected_keys
    assert rec["dialog_checked"] == rec["state_since"]
    if check_hold:
        assert rec["stopping_at"] is None
        assert rec["bg_until"] == NOW + 600
        assert logs == ["exit Coord-a cancelled: background work is running; left alone for 10 min"]
        assert rec["clean_on_exit"] is None and rec["seat_resume"] is None
    if not pending or record in ("none", "identity-only"):
        assert rec.get("bg_until") is None
        assert rec["clean_on_exit"] is True
        assert rec["seat_resume"] == "a"
    if mode == "permission":
        assert logs == []
