# codechi:test zut
import pytest

from loop_support import SCREEN_EMPTY, SCREEN_MAIN_VIEW, SCREEN_SUBAGENT_VIEW, SCREEN_SUGGESTION, SCREEN_TYPED


class ScreenTests:
    __test__ = True

    @pytest.mark.parametrize("text, expected", [
        pytest.param(SCREEN_SUGGESTION, "", id="suggestion"),
        pytest.param(SCREEN_EMPTY, "", id="empty"),
        pytest.param(SCREEN_TYPED, "please also check the", id="typed"),
        pytest.param("no input box here\n", None, id="no-input-box"),
        pytest.param(SCREEN_TYPED.replace("please also check the\x1b[0m\n", "first line\x1b[0m\n  second line\x1b[0m\n"),
                     "first line second line", id="wrapped"),
        *(pytest.param(SCREEN_TYPED.replace("please also check the", code + "half a thought"), expected, id=name)
          for name, code, expected in (
              ("truecolour", "\x1b[38;2;255;255;255m", "half a thought"),
              ("palette-colour-2", "\x1b[38;5;2m", "half a thought"),
              ("truecolour-background", "\x1b[48;2;1;2;3m", "half a thought"),
              ("truecolour-with-colons", "\x1b[38:2::1:2:3m", "half a thought"),
              ("faint-after-truecolour", "\x1b[38;2;255;255;255m\x1b[2m", ""),
              ("faint-and-colour-in-one-code", "\x1b[2;38;5;7m", ""))),
    ])
    def test_draft(self, text, expected):
        from dan.screen import reader as screen
        assert screen.draft(text) == expected

    @pytest.mark.parametrize("text, expected", [
        pytest.param(SCREEN_SUBAGENT_VIEW, "request-lead", id="agent-list-shows-an-agent"),
        pytest.param(SCREEN_MAIN_VIEW, None, id="agent-list-shows-main"),
        pytest.param(SCREEN_SUGGESTION, None, id="suggestion"),
        pytest.param(SCREEN_TYPED, None, id="other-text"),
        pytest.param(SCREEN_SUGGESTION.replace("Smoke task 4", "Message @kong…"), None, id="placeholder"),
        pytest.param(SCREEN_TYPED.replace("please also check the", "Message @kong…"), None,
                     id="typed-message-is-not-a-view"),
        pytest.param(SCREEN_SUBAGENT_VIEW.replace("  ◯ main", "  ◯ scout"), None, id="agent-list-without-main"),
        pytest.param(SCREEN_SUBAGENT_VIEW.replace("  ⏺ request-lead", "  ◯ request-lead"), None,
                     id="agent-list-shows-no-row"),
    ])
    def test_agent_view(self, text, expected):
        from dan.screen import reader as screen
        assert screen.agent_view(text) == expected
