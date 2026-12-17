# codechi:test rit
"""Unit tests for extracting shell runner case names."""

from check_names import check_names


def test_case_lines_and_shell_quoted_literals():
    text = r'''# check "ignored comment" true
  check plain true
    check "a \"quote\" and \$cash" true
check 'single quoted name' true
check 'single $cash' true
not_check "ignored" true
'''
    assert check_names(text) == ["plain", 'a "quote" and $cash', "single quoted name", "single $cash"]


def test_step_calls_are_cases_but_its_definition_is_not():
    text = '''step() {
  :
}
step "s name" "true"
'''
    assert check_names(text) == ["s name"]


def test_command_substitution_yields_each_quoted_candidate():
    text = '''check "$(woke "first; still first" "second's watch; still second")" "true"
'''
    assert set(check_names(text)) == {"first; still first", "second's watch; still second"}


def test_positional_parameters_expand_at_function_call_sites():
    text = '''fc() {
  check "$1: moved" "true"
}
fc broken-x
fc absent-x
'''
    assert set(check_names(text)) == {"broken-x: moved", "absent-x: moved"}


def test_positional_basename_expands_at_function_call_sites():
    text = '''fc() {
  check "${2##*/}: moved" "true"
}
fc ignored "$T/moot.toml"
fc ignored /other/second.toml
'''
    assert set(check_names(text)) == {"moot.toml: moved", "second.toml: moved"}


def test_local_command_result_expands_echoed_verdict_words():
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


def test_nonliteral_command_result_is_unknown():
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


def test_unresolved_global_variable_is_unknown():
    assert check_names('check "environment (DATA_DIR=$R/data)" true\n') == [None]


def test_unparseable_first_argument_is_unknown():
    assert check_names('check "unterminated\n') == [None]


def test_positional_literal_and_expansion_calls_give_literal_and_unknown():
    text = '''fc() {
  check "$1: moved" "true"
}
fc broken-x
fc "$X"
'''
    assert check_names(text) == ["broken-x: moved", None]


def test_positional_in_uncalled_function_is_unknown():
    text = '''fc() {
  check "$1: moved" "true"
}
'''
    assert check_names(text) == [None]


def test_command_substitution_without_literal_argument_is_unknown():
    assert check_names('check "$(cmd "$x")" true\n') == [None]


def test_command_substitution_with_literal_and_unresolved_argument():
    assert check_names('check "$(list "a" "$x")" true\n') == ["a", None]


def test_midword_command_substitution_is_unknown():
    assert check_names('check "today: $(date)" true\n') == [None]


def test_default_parameter_expansion_is_unknown():
    assert check_names('check "${X:-d}" true\n') == [None]
