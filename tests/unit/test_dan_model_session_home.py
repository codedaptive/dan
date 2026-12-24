# codechi:test zut
from pathlib import Path

import pytest

from dan.model.team import Session


@pytest.mark.parametrize("kwargs, expected", [
    pytest.param({"home": Path("/seats/alpha")}, Path("/seats/alpha"), id="explicit-home"),
    pytest.param({}, None, id="default-home"),
])
def test_session_home(kwargs, expected):
    session = Session(key="alpha", display="Coord-alpha", kind="lane", agent="fixture-alpha", cwd=Path("/base/alpha"), **kwargs)
    if expected is None:
        assert session.home is None
    else:
        assert session.home == expected
