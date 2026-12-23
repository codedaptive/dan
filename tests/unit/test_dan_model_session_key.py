# codechi:test zut
import pytest

from dan.model.session_key import session_key


@pytest.mark.parametrize(
    ("environ", "expected"),
    [
        ({"CODETEAM_SESSION": "Coord-hooks"}, "Coord-hooks"),
        ({"CODETEAM_SESSION": "Coord-hooks", "OTHER": "x"}, "Coord-hooks"),
        ({}, None),
        ({"OTHER": "x"}, None),
        ({"CODETEAM_SESSION": ""}, None),
    ],
)
def test_session_key(environ, expected):
    assert session_key(environ) == expected
