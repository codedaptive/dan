"""Unit tests for the selector's literal word-start matching contract."""
import importlib.util
from pathlib import Path
import string
import subprocess
import sys

import pytest


RUNTIME = Path(__file__).resolve().parent


@pytest.fixture
def picks():
    path = RUNTIME / "picks.py"
    spec = importlib.util.spec_from_file_location("picks_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.picks


@pytest.mark.parametrize(
    "selector,name,expected",
    [
        ("rit_", "rit_walls", True),
        ("rit_", "walls: rit_x", True),
        ("rit_", "inherit_x", False),
        ("rit_", "test_rit_x", False),
        ("rit.name", "ritXname", False),
        ("rit_", "RIT_x", False),
        ("rit_", "a/rit_b", True),
    ],
    # Ids that do not name the selector, so these tests never pass for repo integration tests under it.
    ids=["bare", "after-space", "inside-word", "after-underscore", "literal-dot", "case", "after-slash"],
)
def test_worked_examples(picks, selector, name, expected):
    assert picks(selector, name) is expected


def test_ascii_word_prefixes_do_not_start_a_match(picks):
    for char in string.ascii_letters + string.digits + "_":
        assert picks("rit_", char + "rit_x") is False, char


def test_non_word_prefixes_start_a_match(picks):
    for char in " /:-.[]\n\té中":
        assert picks("rit_", char + "rit_x") is True, repr(char)


@pytest.mark.parametrize("selector", ["rit_", ".", "a+b", "[x]", "(x)", "\\", "*?"],
                         ids=["underscore", "dot", "plus", "brackets", "parens", "backslash", "glob"])
def test_selector_matches_itself_literally(picks, selector):
    assert picks(selector, selector) is True


@pytest.mark.parametrize("name,expected", [("walls: rit_x", 0), ("test_rit_x", 1)], ids=["picked", "not-picked"])
def test_selector_cli_reads_stdin(name, expected):
    result = subprocess.run(
        [sys.executable, str(RUNTIME / "picks.py"), "rit_"],
        input=name, capture_output=True, text=True,
    )
    assert result.returncode == expected, result.stderr


def test_current_shell_suite_has_no_selected_case(picks):
    assert picks("rit_", (RUNTIME.parent / "run.sh").read_text()) is False
