# codechi:test zut
import pytest

from dan.model.team_name import team_name


@pytest.mark.parametrize("product,stem,expected", [
    ("sample", "team", "sample"),
    ("", "team", "team"),
    (None, "team", "team"),
    (5, "team", "team"),
])
def test_team_name(product, stem, expected):
    assert team_name(product, stem) == expected
