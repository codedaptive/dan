# codechi:test zut
import pytest

from dan.model.team_session import team_session


@pytest.mark.parametrize("product,expected", [
    pytest.param("codeteam", "dan-codeteam", id="codeteam"),
    pytest.param("moot", "dan-moot", id="moot"),
])
def test_team_session(product, expected):
    assert team_session(product) == expected
