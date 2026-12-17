# codechi:test rit
"""Case-name selection ignores shell syntax and preserves unknown names."""
import pytest
from picks_a_case import picks_a_case
from check_names import check_names


@pytest.mark.parametrize(
    "selector,text",
    [
        ("cases_start", 'source "$R/cases_start.sh"\ncases_start "$0"\ncheck "actual" true\n'),
        ("case_picked", 'check() { case_picked "$1" || return; }\ncheck "actual" true\n'),
        ("commentword", '# commentword\ncheck "actual" true\n'),
        ("bodyword", 'check "actual" "echo bodyword"\n'),
    ],
    ids=["wiring", "definition", "comment", "body"],
)
def test_non_case_text_does_not_pick(selector, text):
    assert picks_a_case(selector, text) is False


def test_word_start_in_case_name_is_picked():
    assert picks_a_case("walls", 'check "lane: walls checked" true\n') is True


def test_unparseable_name_picks_conservatively():
    assert picks_a_case("anything", 'check "unterminated\n') is True


ROW_RUNNER = '''\
push_verdict() { python3 -c "import sys; print(sys.argv[1])" "$1" 2>/dev/null || echo error; }
ROW() {
  local pv gv
  pv=$(push_verdict "$2")
  check "walls table: $2 is $1 (push-up $pv, guard $gv)" "true"
}
ROW allowed AKit
ROW refused tooling
'''


def test_unresolved_print_helper_output_picks_conservatively():
    assert picks_a_case("push-up allowed", ROW_RUNNER) is True


def test_unresolved_global_in_name_picks_conservatively():
    assert picks_a_case("some-root/data", 'check "covered (DATA_DIR=$R/data)" true\n') is True


def test_mixed_command_substitution_picks_unresolved_case_conservatively():
    assert picks_a_case("zzz", 'check "$(list "a" "$x")" true\n') is True


@pytest.mark.parametrize(
    "selector,text,expected",
    [("same name", 'fc() {\n  check "row $1" true\n  check "same name" true\n}\nfc a\nfc b\nfc c\n', "3")],
    ids=["repeated-name"],
)
def test_repeated_cases_are_counted(selector, text, expected):
    assert check_names(text).count(selector) == int(expected)
