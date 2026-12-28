# codechi:test zut

import pytest

from dan.hooks.words.text_slots import text_slots


@pytest.mark.parametrize("cmd,verb,args,expected", [
    pytest.param("git", "commit", ["-m", "one", "--message", "two"], [1, 3], id="git-message-flags"),
    pytest.param("git", "commit", ["-m", "one", "--", "--message", "two"], [1], id="git-double-dash-stops"),
    pytest.param("ccwuji", "save", ["message"], [0], id="ccwuji-one-argument"),
    pytest.param("ccwuji", "save", ["one", "two"], [], id="ccwuji-two-arguments"),
    pytest.param("codeteam", "say", ["M", "general", "X", "NOTE", "Y", "one", "two"], [5, 6], id="codeteam-say"),
    pytest.param("codeteam2", "say", ["M", "general", "X", "NOTE", "Y", "one"], [5], id="codeteam2-say"),
    pytest.param("ccdan", "say", ["M", "general", "X", "NOTE", "Y", "one"], [5], id="ccdan-say"),
    pytest.param("codeteam2", "say", ["--no-wake", "M", "general", "X", "NOTE", "Y", "one"], [6], id="codeteam2-no-wake"),
    pytest.param("codeteam2", "say", ["--no", "M", "general", "X", "NOTE", "Y", "one"], [6], id="codeteam2-no-prefix"),
    pytest.param("codeteam2", "say", ["-n", "M", "general", "X", "NOTE", "Y", "one"], [5, 6], id="short-flag-counts"),
    pytest.param("frob", "say", ["M", "general", "X", "NOTE", "Y", "one"], [], id="unknown-command"),
    pytest.param("codeteam", "other", ["M", "general", "X", "NOTE", "Y", "one"], [], id="unknown-verb"),
])
def test_text_slots(cmd, verb, args, expected):
    assert text_slots(cmd, verb, args) == expected
