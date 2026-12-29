# codechi:test zut
import pytest

from dan.screen import codex_screen
from dan.testing.scheduler_codex import APPROVAL, APPROVAL_NO, IDLE, LOGIN, RECONNECT, TRUST, WORKING, FakeCodexScreen


@pytest.mark.parametrize("reader", [pytest.param(codex_screen, id="reader"),
                                    pytest.param(FakeCodexScreen, id="stand-in")])
@pytest.mark.parametrize("text, expected", [
    pytest.param(APPROVAL, True, id="approval"),
    pytest.param(APPROVAL_NO, True, id="approval-no-selected"),
    pytest.param(IDLE, True, id="idle"),
    pytest.param(WORKING, True, id="working"),
    pytest.param(RECONNECT, True, id="reconnecting"),
    pytest.param(TRUST, False, id="trust"),
    pytest.param(LOGIN, False, id="login"),
    pytest.param("an unrecognised screen", False, id="unknown"),
])
def test_known(reader, text, expected):
    assert reader.known(text) is expected


@pytest.mark.parametrize("reader", [pytest.param(codex_screen, id="reader"),
                                    pytest.param(FakeCodexScreen, id="stand-in")])
@pytest.mark.parametrize("text, expected", [
    pytest.param(IDLE, True, id="focused-empty"),
    pytest.param(WORKING, False, id="working"),
    pytest.param(RECONNECT, False, id="reconnecting"),
    pytest.param(APPROVAL, False, id="approval"),
    pytest.param(IDLE.replace("› Ask Codex", "  Ask Codex"), False, id="missing-focus"),
    pytest.param(IDLE.replace("Ask Codex to do anything", "unfinished draft"), False, id="draft"),
])
def test_composer_ready(reader, text, expected):
    assert reader.composer_ready(text) is expected


@pytest.mark.parametrize("reader", [pytest.param(codex_screen, id="reader"),
                                    pytest.param(FakeCodexScreen, id="stand-in")])
@pytest.mark.parametrize("text, command", [
    pytest.param(APPROVAL, "touch note.txt", id="approval"),
    pytest.param(APPROVAL_NO, "touch note.txt", id="approval-no-selected"),
    pytest.param(TRUST, None, id="trust"),
    pytest.param(LOGIN, None, id="login"),
    pytest.param(IDLE, None, id="idle"),
])
def test_permission_prompt(reader, text, command):
    prompt = reader.permission_prompt(text)
    if command is None:
        assert prompt is None
    else:
        assert isinstance(prompt, dict)
        assert prompt["no"] == "3"
        assert prompt["command"] == command


@pytest.mark.parametrize("reader", [pytest.param(codex_screen, id="reader"),
                                    pytest.param(FakeCodexScreen, id="stand-in")])
@pytest.mark.parametrize("text, expected", [
    pytest.param(TRUST, True, id="trust"),
    pytest.param(IDLE, False, id="idle"),
    pytest.param(APPROVAL, False, id="approval"),
])
def test_trust_prompt(reader, text, expected):
    assert reader.trust_prompt(text) is expected

