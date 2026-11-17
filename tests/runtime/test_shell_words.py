"""Unit tests for shell command word parsing."""
import importlib.util
from pathlib import Path

import pytest


_path = Path(__file__).resolve().parent / "shell_words.py"
_spec = importlib.util.spec_from_file_location("shell_words_under_test", _path)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
shell_words = _module.shell_words


def test_plain_words():
    assert list(shell_words("check alpha true")) == [
        (("lit", "check"),),
        (("lit", "alpha"),),
        (("lit", "true"),),
    ]


def test_double_quoted_escapes_are_unquoted():
    assert list(shell_words(r'''check "a \"quote\" and \$cash"''')) == [
        (("lit", "check"),),
        (("lit", 'a "quote" and $cash'),),
    ]


def test_single_quoted_text_is_literal():
    assert list(shell_words("check 'a $word; literal'")) == [
        (("lit", "check"),),
        (("lit", "a $word; literal"),),
    ]


def test_quoted_command_substitution_is_one_word():
    assert list(shell_words('''check "$(woke "a b" "Kong's c; d")" true''')) == [
        (("lit", "check"),),
        (("cmd", '''woke "a b" "Kong's c; d"''', '''$(woke "a b" "Kong's c; d")'''),),
        (("lit", "true"),),
    ]


def test_nested_command_substitution_with_quotes_is_one_word():
    assert list(shell_words('''check "$(outer "$(inner "x y")" "done")"''')) == [
        (("lit", "check"),),
        (("cmd", '''outer "$(inner "x y")" "done"''', '''$(outer "$(inner "x y")" "done")'''),),
    ]


def test_braced_basename_parameter_keeps_raw_expansion():
    assert list(shell_words('check "under ${7##*/}"')) == [
        (("lit", "check"),),
        (("lit", "under "), ("param", "7", "##*/", "${7##*/}")),
    ]


@pytest.mark.parametrize(
    "text",
    ['check "unclosed', "check ${7##*/", "check $(woke"],
    ids=["double-quote", "braced-parameter", "command-substitution"],
)
def test_unclosed_construct_raises_value_error(text):
    with pytest.raises(ValueError):
        list(shell_words(text))
