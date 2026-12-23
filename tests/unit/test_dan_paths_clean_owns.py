# codechi:test zut
import pytest

from dan.paths.clean_owns import clean_owns


@pytest.mark.parametrize("entries,expected", [
    pytest.param([" lib/x "], ("lib/x",), id="spaces"),
    pytest.param(["/lib/x/"], ("lib/x",), id="leading-trailing-slash"),
    pytest.param([" /lib/x/ "], ("lib/x",), id="both"),
    pytest.param(["/ foo"], ("foo",), id="slash-then-space"),
    pytest.param(["a", "", " / ", "/", " ", "b"], ("a", "b"), id="empty-dropped"),
    pytest.param(["a/b/c"], ("a/b/c",), id="inner-slash-kept"),
    pytest.param(["z", "a"], ("z", "a"), id="order-kept"),
    pytest.param((entry for entry in [" /x/ ", "y"]), ("x", "y"), id="generator"),
])
def test_clean_owns(entries, expected):
    assert clean_owns(entries) == expected
