# codechi:test zut
import pytest

from dan.testsel.defines_selected_test import defines_selected_test


@pytest.mark.parametrize(
    "text,selector,expected",
    [
        pytest.param("def rit_case(): pass", "rit_", True, id="python-plain"),
        pytest.param("def test_rit_case(): pass", "rit_", True, id="python-test-prefix"),
        pytest.param("fn rit_case() {}", "rit_", True, id="rust"),
        pytest.param("func rit_case() {}", "rit_", True, id="swift"),
        pytest.param("function rit_js() {}", "rit_", True, id="javascript"),
        pytest.param("fn rit_case", "rit_", True, id="rust-truncated"),
        pytest.param("def rit_case", "rit_", True, id="python-truncated"),
        pytest.param("def rit_case_extra(): pass", "rit_case", True, id="name-prefix"),
        pytest.param("def inherit_case(): pass", "rit_", False, id="substring"),
        pytest.param("def other_rit_case(): pass", "rit_", False, id="after-underscore"),
        pytest.param("def rat_case(): pass", "r.t_", False, id="literal-selector"),
        pytest.param("rit_case is selected", "rit_", False, id="mention"),
        pytest.param("# def rit_case(): pass", "rit_", False, id="python-comment"),
        pytest.param("// fn rit_case() {}", "rit_", False, id="rust-comment"),
        pytest.param('message = "def rit_case(): pass"', "rit_", False, id="quoted"),
        pytest.param('"""\ndef rit_case(): pass\n"""', "rit_", False, id="multiline-quoted"),
    ],
)
def test_defines_selected_test(text, selector, expected):
    assert defines_selected_test(text, selector) is expected
