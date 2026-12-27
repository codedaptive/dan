# codechi:test zut
import pytest

from dan.paths.is_fixtures_path import is_fixtures_path


@pytest.mark.parametrize("parts,expected", [
    pytest.param(("Tests", "Fixtures", "p"), True, id="tests-fixtures"),
    pytest.param(("v2", "tests", "fixtures", "codex"), True, id="lowercase-fixtures"),
    pytest.param(("Fixtures",), True, id="lone-fixtures"),
    pytest.param(("a", "b", "c", "fixtures", "d"), True, id="fixtures-at-depth"),
    pytest.param(("Tests", "unit"), False, id="tests-unit"),
    pytest.param(("Tests",), False, id="lone-tests"),
    pytest.param(("fixtures_helpers",), False, id="fixtures-helpers"),
    pytest.param((), False, id="empty"),
])
def test_is_fixtures_path(parts, expected):
    assert is_fixtures_path(parts) is expected
