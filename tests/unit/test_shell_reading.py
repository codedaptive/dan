# codechi:test zut

import pytest

from dan.hooks.words.shell_value import shell_value
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.case_patterns import case_patterns
from dan.hooks.zone_guard.runner_arguments import runner_arguments
from dan.hooks.zone_guard.trailing_comment import trailing_comment


@pytest.mark.parametrize("word,variables,expected", [
    pytest.param(r"cost\$5", {}, "cost$5", id="literal-price"),
    pytest.param(r"\$Y", {}, "$Y", id="literal-name"),
    pytest.param(r"\\$Y", {}, None, id="backslash-unknown-name"),
    pytest.param(r"\\$Y", {"Y": "v"}, r"\v", id="backslash-known-name"),
    pytest.param(r"\\\$Y", {}, r"\$Y", id="backslash-literal-dollar"),
    pytest.param(r"a\\b", {}, r"a\\b", id="keep-backslash-pair"),
    pytest.param(r"a\b", {}, r"a\b", id="keep-single-backslash"),
    pytest.param("$Y", {"Y": "v"}, "v", id="known-name"),
    pytest.param("$Y", {}, None, id="unknown-name"),
    pytest.param("${Y}/x", {"Y": "v"}, "v/x", id="braced-name"),
    pytest.param("$(x)", {}, None, id="command-substitution"),
    pytest.param("a`b`", {}, None, id="backticks"),
])
def test_shell_value(word, variables, expected):
    assert shell_value(word, variables) == expected


@pytest.mark.parametrize("cmd,expected", [
    pytest.param(r'echo "\\$Y"', ["echo", r"\\$Y"], id="double-quoted-pair"),
    pytest.param(r"echo \\$Y", ["echo", r"\\$Y"], id="unquoted-pair"),
    pytest.param(r'echo "\$Y"', ["echo", r"\$Y"], id="double-quoted-dollar"),
    pytest.param(r"echo '\\$Y'", ["echo", r"\\$Y"], id="single-quoted-pair"),
    pytest.param(r'echo "a\\b"', ["echo", r"a\b"], id="pair-before-letter"),
    pytest.param(r"echo '\'$Y", ["echo", r"\\$Y"], id="single-quoted-backslash-before-dollar"),
    pytest.param(r'echo "\\"$Y', ["echo", r"\\$Y"], id="double-quoted-backslash-before-dollar"),
])
def test_tokens(cmd, expected):
    assert tokens(cmd) == expected


@pytest.mark.parametrize("cmd,expected", [
    pytest.param('''echo "see #1" it's''', False, id="quoted-hash"),
    pytest.param(r"echo $'a\'#' it's", False, id="ansi-escaped-quote"),
    pytest.param("echo a #b", True, id="word-start"),
    pytest.param("echo $'a' # it's", True, id="after-ansi-quote"),
    pytest.param(r"echo a\ #b", False, id="escaped-space"),
])
def test_trailing_comment(cmd, expected):
    assert trailing_comment(cmd) is expected


@pytest.mark.parametrize("line,expected", [
    pytest.param('case "$f" in */v/*) rm f ;; *) ;; esac', [True, False, True, False], id="two-patterns"),
    pytest.param('case "$f" in\n  */v/*) rm f ;;\nesac', [True, True, False, False], id="multiline-case"),
    pytest.param('echo ";;"; rm f', [False, False], id="quoted-terminator"),
])
def test_case_patterns(line, expected):
    assert case_patterns(tokens(line)) == expected


@pytest.mark.parametrize("cmd,words,expected", [
    pytest.param("python3", ["python3", "-c", "CODE", "x"], [("-c", ["CODE", "x"]), ("x", [])], id="python-code"),
    pytest.param("python3", ["python3", "-cCODE", "x"], [("x", [])], id="python-attached-code"),
    pytest.param("perl", ["perl", "-ne", "CODE", "f"], [("-ne", ["CODE", "f"]), ("f", [])], id="perl-cluster"),
    pytest.param("bash", ["bash", "-c", "CODE"], [("-c", ["CODE"]), ("CODE", [])], id="bash-script"),
    pytest.param("sed", ["sed", "1d;$d", "file"], [("file", [])], id="sed-script-data"),
    pytest.param("sed", ["sed", "1e rm x", "file"], [("1e rm x", ["file"]), ("file", [])], id="sed-execute-script"),
    pytest.param("codeteam2", ["codeteam2", "say", "M", "c", "s", "T", "TO", "body", "words"],
                 [("M", ["c", "s", "T", "TO"]), ("c", ["s", "T", "TO"]), ("s", ["T", "TO"]),
                  ("T", ["TO"]), ("TO", [])], id="say-body"),
    pytest.param("codeteam2", ["codeteam2", "--no-wake", "say", "M", "c", "s", "T", "TO", "body", "words"],
                 [("M", ["c", "s", "T", "TO"]), ("c", ["s", "T", "TO"]), ("s", ["T", "TO"]),
                  ("T", ["TO"]), ("TO", [])], id="no-wake-before-say"),
    pytest.param("codeteam2", ["codeteam2", "say", "--no-wake", "M", "c", "s", "T", "TO", "body", "words"],
                 [("M", ["c", "s", "T", "TO"]), ("c", ["s", "T", "TO"]), ("s", ["T", "TO"]),
                  ("T", ["TO"]), ("TO", [])], id="no-wake-after-say"),
    pytest.param("codeteam2", ["codeteam2", "nudge", "X", "a", "b"],
                 [("nudge", ["X", "a", "b"]), ("X", ["a", "b"]), ("a", ["b"]), ("b", [])],
                 id="non-say-unchanged"),
])
def test_runner_arguments(cmd, words, expected):
    assert runner_arguments(cmd, words) == expected
