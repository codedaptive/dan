# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.manifest.seat_harness import seat_harness
from dan.scheduler.screen_for_seat import screen_for_seat
from dan.screen.codex_screen import CodexScreen
from dan.testing.scheduler_codex import seat_harness_stand_in


FIXTURES = Path(__file__).parent / "fixtures" / "codex" / "panes"


@pytest.mark.parametrize("pane,expected", [
    pytest.param("idle-after-turn.txt", (None, None, None, None, False, "", False), id="idle-after-turn"),
    pytest.param("idle-startup.txt", (None, None, None, None, False, "", False), id="idle-startup"),
    pytest.param(
        "working.txt",
        ("Working (3s • esc to interrupt) · 1 background terminal running · /ps to view · /stop to close", None, None, None, False, "", False),
        id="working",
    ),
    pytest.param(
        "retry-reconnecting.txt",
        ("Reconnecting... waiting for network (9s • esc to interrupt)",
         "Reconnecting... waiting for network (9s • esc to interrupt)", None, None, False, "", False),
        id="retry-reconnecting",
    ),
    pytest.param(
        "retry-reconnecting-long.txt",
        ("Reconnecting... waiting for network (54s • esc to interrupt)",
         "Reconnecting... waiting for network (54s • esc to interrupt)", None, None, False, "", False),
        id="retry-reconnecting-long",
    ),
    pytest.param("retry-interrupted-by-escape.txt", (None, None, None, None, False, "", False), id="retry-interrupted-by-escape"),
    pytest.param(
        "error-unknown-model.txt",
        (None, None, "unknown provider for model no-such-model-toy", None, False, "", False),
        id="error-unknown-model",
    ),
    pytest.param(
        "permission-prompt.txt",
        (None, None, None, {"no": "3", "command": "touch note.txt", "selected": "1"}, False, None, False),
        id="permission-prompt",
    ),
    pytest.param("status-dialog.txt", (None, None, None, None, False, None, False), id="status-dialog"),
    pytest.param("hook-trust-prompt.txt", (None, None, None, None, True, None, False), id="hook-trust-prompt"),
    pytest.param("folder-trust-prompt.txt", (None, None, None, None, True, None, False), id="folder-trust-prompt"),
    pytest.param("compact-typed.txt", (None, None, None, None, False, "/compact", False), id="compact-typed"),
    pytest.param(
        "typed-enter-swallowed.txt",
        (None, None, None, None, False,
         "Run the shell command `sleep 10; cat calc.py` and then tell me in one line what calc.py does.", False),
        id="typed-enter-swallowed",
    ),
])
def test_codex_screen(pane, expected):
    rt = SimpleNamespace(
        seat_harness=seat_harness_stand_in({"a": "codex"}),
        team=SimpleNamespace(data=SimpleNamespace(manifest={})),
        ports=SimpleNamespace(screen=object()),
        codex_screen=CodexScreen(object()),
    )
    screen = screen_for_seat(rt, SimpleNamespace(key="a"))
    text = (FIXTURES / pane).read_text()
    assert (
        screen.status(text),
        screen.retry_line(text),
        screen.api_error(text),
        screen.permission_prompt(text),
        screen.trust_prompt(text),
        screen.draft(text),
        screen.insert_mode(text),
    ) == expected


@pytest.mark.parametrize("pane,expected", [
    pytest.param("compacting-manual.txt", "Compacting context (2s • esc to interrupt)", id="compacting-manual"),
    pytest.param("compacted-automatic.txt", "Context compacted · 3s", id="compacted-automatic"),
    pytest.param("compacted-manual.txt", "Context compacted · 4s", id="compacted-manual"),
    pytest.param("idle-after-turn.txt", None, id="idle-after-turn"),
    pytest.param("compact-typed.txt", None, id="compact-typed"),
])
def test_codex_screen_compaction(pane, expected):
    assert CodexScreen(object()).compaction((FIXTURES / pane).read_text()) == expected


@pytest.mark.parametrize("harness,expected_codex", [
    pytest.param("codex", True, id="codex-wired"),
    pytest.param("claude_code", False, id="explicit-claude"),
    pytest.param(None, False, id="default-claude"),
])
def test_screen_for_seat(harness, expected_codex):
    rt = SimpleNamespace(
        team=SimpleNamespace(data=SimpleNamespace(manifest={})),
        ports=SimpleNamespace(screen=object()),
        codex_screen=object(),
        seat_harness=seat_harness,
    )
    if harness is not None:
        rt.seat_harness = seat_harness_stand_in({"a": harness})
    expected = rt.codex_screen if expected_codex else rt.ports.screen
    assert screen_for_seat(rt, SimpleNamespace(key="a")) is expected
