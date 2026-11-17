"""Unit tests for extracting shell runner case names."""
import importlib.util
from pathlib import Path
import sys
from types import ModuleType
from unittest.mock import patch

import pytest


_path = Path(__file__).resolve().parent / "check_names.py"
_spec = importlib.util.spec_from_file_location("check_names_under_test", _path)
_module = importlib.util.module_from_spec(_spec)
_stub = ModuleType("shell_words")
_stub.shell_words = None
with patch.dict(sys.modules, {"shell_words": _stub}):
    _spec.loader.exec_module(_module)
check_names = _module.check_names


@pytest.fixture
def words(monkeypatch):
    def install(table):
        def fake(text):
            assert text in table, f"unexpected shell_words input: {text!r}"
            result = table[text]
            if isinstance(result, Exception):
                raise result
            yield from result

        monkeypatch.setattr(_module, "shell_words", fake)
    return install


def test_case_lines_and_shell_quoted_literals(words):
    words({
        ' plain true': [(('lit', 'plain'),)],
        r' "a \"quote\" and \$cash" true': [(('lit', 'a "quote" and $cash'),)],
        " 'single quoted name' true": [(('lit', 'single quoted name'),)],
        " 'single $cash' true": [(('lit', 'single $cash'),)],
    })
    text = r'''# check "ignored comment" true
  check plain true
    check "a \"quote\" and \$cash" true
check 'single quoted name' true
check 'single $cash' true
not_check "ignored" true
'''
    assert check_names(text) == ["plain", 'a "quote" and $cash', "single quoted name", "single $cash"]


def test_step_calls_are_cases_but_its_definition_is_not(words):
    words({' "s name" "true"': [(('lit', 's name'),)]})
    text = '''step() {
  :
}
step "s name" "true"
'''
    assert check_names(text) == ["s name"]


def test_command_substitution_yields_each_quoted_candidate(words):
    words({
        ''' "$(woke "first; still first" "second's watch; still second")" "true"''': [
            (('cmd', '''woke "first; still first" "second's watch; still second"''',
              '''$(woke "first; still first" "second's watch; still second")'''),)
        ],
        '''woke "first; still first" "second's watch; still second"''': [
            (('lit', 'woke'),), (('lit', 'first; still first'),),
            (('lit', "second's watch; still second"),),
        ],
    })
    text = '''check "$(woke "first; still first" "second's watch; still second")" "true"
'''
    assert set(check_names(text)) == {"first; still first", "second's watch; still second"}


def test_positional_parameters_expand_at_function_call_sites(words):
    words({
        ' "$1: moved" "true"': [(('param', '1', '', '$1'), ('lit', ': moved'))],
        ' broken-x': [(('lit', 'broken-x'),)],
        ' absent-x': [(('lit', 'absent-x'),)],
    })
    text = '''fc() {
  check "$1: moved" "true"
}
fc broken-x
fc absent-x
'''
    assert set(check_names(text)) == {"broken-x: moved", "absent-x: moved"}


def test_positional_basename_expands_at_function_call_sites(words):
    words({
        ' "${2##*/}: moved" "true"': [(('param', '2', '##*/', '${2##*/}'), ('lit', ': moved'))],
        ' ignored "$T/moot.toml"': [(('lit', 'ignored'),), (('param', 'T', '', '$T'), ('lit', '/moot.toml'))],
        ' ignored /other/second.toml': [(('lit', 'ignored'),), (('lit', '/other/second.toml'),)],
    })
    text = '''fc() {
  check "${2##*/}: moved" "true"
}
fc ignored "$T/moot.toml"
fc ignored /other/second.toml
'''
    assert set(check_names(text)) == {"moot.toml: moved", "second.toml: moved"}


def test_local_command_result_expands_echoed_verdict_words(words):
    words({' "result: $ROW" "true"': [(('lit', 'result: '), ('param', 'ROW', '', '$ROW'))]})
    text = '''verdict() {
  case "$1" in
    good) echo accepted ;;
    bad) echo rejected ;;
  esac
}
fc() {
  local ROW=$(verdict "$1")
  check "result: $ROW" "true"
}
fc good
'''
    assert set(check_names(text)) == {"result: accepted", "result: rejected"}


def test_nonliteral_command_result_is_unknown(words):
    words({' "verdict: $pv" "true"': [(('lit', 'verdict: '), ('param', 'pv', '', '$pv'))]})
    text = '''push_verdict() {
  python3 verdict.py "$1" || echo error
}
fc() {
  local pv=$(push_verdict "$1")
  check "verdict: $pv" "true"
}
fc allowed
'''
    assert check_names(text) == [None]


def test_unresolved_global_variable_is_unknown(words):
    words({' "environment (DATA_DIR=$R/data)" true': [
        (('lit', 'environment (DATA_DIR='), ('param', 'R', '', '$R'), ('lit', '/data)'))
    ]})
    assert check_names('check "environment (DATA_DIR=$R/data)" true\n') == [None]


def test_unparseable_first_argument_is_unknown(words):
    words({' "unterminated': ValueError('unterminated double quote')})
    assert check_names('check "unterminated\n') == [None]


def test_positional_expansion_argument_is_unknown(words):
    words({
        ' "$1: moved" "true"': [(('param', '1', '', '$1'), ('lit', ': moved'))],
        ' "$X"': [(('param', 'X', '', '$X'),)],
    })
    text = '''fc() {
  check "$1: moved" "true"
}
fc "$X"
'''
    assert check_names(text) == [None]


def test_positional_literal_and_expansion_calls_give_literal_and_unknown(words):
    words({
        ' "$1: moved" "true"': [(('param', '1', '', '$1'), ('lit', ': moved'))],
        ' broken-x': [(('lit', 'broken-x'),)],
        ' "$X"': [(('param', 'X', '', '$X'),)],
    })
    text = '''fc() {
  check "$1: moved" "true"
}
fc broken-x
fc "$X"
'''
    assert check_names(text) == ["broken-x: moved", None]


def test_positional_in_uncalled_function_is_unknown(words):
    words({' "$1: moved" "true"': [(('param', '1', '', '$1'), ('lit', ': moved'))]})
    text = '''fc() {
  check "$1: moved" "true"
}
'''
    assert check_names(text) == [None]


def test_command_substitution_without_literal_argument_is_unknown(words):
    words({
        ' "$(cmd "$x")" true': [(('cmd', 'cmd "$x"', '$(cmd "$x")'),)],
        'cmd "$x"': [(('lit', 'cmd'),), (('param', 'x', '', '$x'),)],
    })
    assert check_names('check "$(cmd "$x")" true\n') == [None]


def test_command_substitution_with_literal_and_unresolved_argument(words):
    words({
        ' "$(list "a" "$x")" true': [(('cmd', 'list "a" "$x"', '$(list "a" "$x")'),)],
        'list "a" "$x"': [(('lit', 'list'),), (('lit', 'a'),), (('param', 'x', '', '$x'),)],
    })
    assert check_names('check "$(list "a" "$x")" true\n') == ["a", None]


def test_midword_command_substitution_is_unknown(words):
    words({' "today: $(date)" true': [(('lit', 'today: '), ('cmd', 'date', '$(date)'))]})
    assert check_names('check "today: $(date)" true\n') == [None]


def test_default_parameter_expansion_is_unknown(words):
    words({' "${X:-d}" true': [(('param', 'X', ':-d', '${X:-d}'),)]})
    assert check_names('check "${X:-d}" true\n') == [None]
