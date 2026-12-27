# codechi:test rit
"""Detect live exit dialogs with either choice selected, but not quoted dialogs or a closed dialog.

confirm_exit presses Stay and holds the exit for pending non-forced stops while background work runs. With no
pending exit, or on a permission prompt, it presses nothing. The forced ("asked") answers and screen_hold's reads
are proven for real in test_loop.py (test_real_screen_hold_exit_dialog, test_real_confirm_exit)."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import TerminalError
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


@pytest.mark.parametrize("reason, pending, mode, expected_keys, hold, record", [
    pytest.param("sleep", True, "close", ["3"], True, "address", id="sleep"),
    pytest.param("idle", True, "close", ["3"], True, "address", id="idle"),
    pytest.param("swap", True, "close", ["3"], True, "address", id="swap"),
    pytest.param("agents", True, "close", ["3"], True, "address", id="agents"),
    pytest.param("asked", True, "unchanged", ["1", "\r"], False, "address", id="pending-forced"),
    pytest.param("sleep", True, "close", [], False, "none", id="pending-no-address"),
    pytest.param("sleep", True, "close", [], False, "identity-only", id="identity-no-address"),
    pytest.param("sleep", False, "close", [], False, "address", id="no-pending"),
    pytest.param("sleep", False, "close", [], False, "confirmed", id="already-confirmed"),
    pytest.param("sleep", True, "unchanged", ["3", "\x1b"], True, "address", id="unchanged"),
    pytest.param("sleep", True, "selected", ["3", "\r"], True, "address", id="selected"),
    pytest.param("sleep", False, "permission", [], False, "address", id="permission"),
    pytest.param("sleep", True, "close", [], False, "no-terminals", id="no-terminals"),
    pytest.param("asked", True, "read-error", [], False, "address", id="forced-read-error"),
    pytest.param("asked", "past-grace", "permission", [], False, "address", id="forced-past-grace-no-dialog"),
])
def test_confirm_exit(tmp_path, reason, pending, mode, expected_keys, hold, record):
    keys, logs, reads = [], [], []
    def on_input(target, key):
        keys.append((target, key))
        if key == "3" and mode in ("close", "selected"):
            terminals.set_screen(target, "❯ " if mode == "close" else DIALOG.replace(
                "❯ 1.", "  1.").replace("  3. Stay", "❯ 3. Stay"))

    terminals = FakeTerminals(on_input=on_input)
    address = terminals.run("agent-a", str(tmp_path), ["claude"]).address
    terminals.write(address, "Allow this permission?" if mode == "permission" else DIALOG)
    read = terminals.read

    def observe_read(target, lines=0, machine=None):
        reads.append((target, lines))
        if mode == "read-error":
            raise TerminalError("finished", "gone")
        return read(target, lines, machine)

    terminals.read = observe_read
    rt = SimpleNamespace(terminals=None if record == "no-terminals" else terminals,
                         team=SimpleNamespace(dir=tmp_path), log=logs.append,
                         clock=loop.clock, ports=loop_screen(), files=loop.files)
    rec = {"stop_reason": reason, "stopping_at": 999_909.0 if pending == "past-grace" else NOW - 1 if pending else None,
           "exit_confirmed": not pending, "state_since": NOW - 120,
           "clean_on_exit": True, "seat_resume": "a"}
    if record in ("address", "confirmed", "no-terminals"):
        rec.update(seat_run(address))
    if record == "identity-only":
        rec["identity"] = {"pid": 4100, "birth": 1000.0}
    if record == "confirmed":
        rec["stopping_at"] = NOW - 1
    with patch.object(loop.clock, "now", return_value=NOW):
        Runtime.confirm_exit(rt, SESSION, {"a": rec})
    assert keys == [(address, key) for key in expected_keys]
    assert rec["dialog_checked"] == rec["state_since"]
    if record in ("none", "identity-only", "confirmed", "no-terminals") or not pending:
        assert reads == []
        assert rec.get("bg_until") is None
        assert rec["clean_on_exit"] is True
        assert rec["seat_resume"] == "a"
    else:
        assert reads and all(item == (address, 20) for item in reads)
    if hold:
        assert rec["stopping_at"] is None
        assert rec["bg_until"] == 1_000_600.0
        assert logs == ["exit Coord-a cancelled: background work is running; left alone for 10 min"]
        assert rec["clean_on_exit"] is None and rec["seat_resume"] is None
    if mode == "read-error":
        assert rec["stopping_at"] is None
    if pending == "past-grace":
        assert rec["stopping_at"] is None
        assert any("unexpected dialog left for a person" in line for line in logs)


@pytest.mark.parametrize("choice, selected, mode, expected, keys", [
    pytest.param("1. Exit and stop tasks", 1, "close", None, ["1"], id="exit-close"),
    pytest.param("1. Exit and stop tasks", 1, "unchanged", "enter", ["1", "\r"], id="exit-selected"),
    pytest.param("1. Exit and stop tasks", 2, "unchanged", "esc", ["1", "\x1b"], id="exit-elsewhere"),
    pytest.param("3. Stay", 1, "close", None, ["3"], id="stay-close"),
    pytest.param("3. Stay", 3, "unchanged", "enter", ["3", "\r"], id="stay-selected"),
    pytest.param("3. Stay", 2, "unchanged", "esc", ["3", "\x1b"], id="stay-elsewhere"),
    pytest.param("1. Exit and stop tasks", 1, "read-error", "error", ["1"], id="read-error"),
    pytest.param("3. Stay", 3, "key-error", "error", [], id="key-error"),
])
def test_answer_exit_dialog(tmp_path, choice, selected, mode, expected, keys):
    from dan.scheduler.answer_exit_dialog import answer_exit_dialog
    from loop_support import ExitDialogPane

    sent = []
    pane = ExitDialogPane(selected, mode)
    def on_input(target, text):
        sent.append((target, text))
        terminals.set_screen(target, pane.press(text))

    terminals = FakeTerminals(on_input=on_input)
    address = terminals.run("seat", str(tmp_path), ["claude"]).address
    terminals.write(address, pane.screen())
    if mode == "read-error":
        def refuse_read(*args, **kwargs):
            raise TerminalError("finished", "gone")
        terminals.read = refuse_read
    if mode == "key-error":
        def refuse_keys(*args, **kwargs):
            raise TerminalError("finished", "gone")
        terminals.keys = refuse_keys
    if expected == "error":
        with pytest.raises(TerminalError):
            answer_exit_dialog(terminals, loop_screen().screen, address, choice)
    else:
        assert answer_exit_dialog(terminals, loop_screen().screen, address, choice) == expected
    assert sent == [(address, key) for key in keys]
