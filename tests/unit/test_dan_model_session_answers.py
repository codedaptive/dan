# codechi:test zut
from pathlib import Path

import pytest

from dan.model.team import Session


@pytest.mark.parametrize("name, expected", [
    ("alpha", True),
    ("fixture-alpha", True),
    ("Coord-alpha", True),
    ("cOoRd-AlPhA", True),
    ("beta", False),
    ("ALPHA", False),
])
def test_session_answers(name, expected):
    session = Session(key="alpha", display="Coord-alpha", kind="lane", agent="fixture-alpha", cwd=Path("/base/alpha"))
    assert session.answers(name) is expected
