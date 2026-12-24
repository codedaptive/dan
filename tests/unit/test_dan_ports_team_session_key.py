# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.hook_team import FakeHookTeam
from dan.model.team import Session
from dan.ports.team_session_key import team_session_key

SESSION = Session(
    key="alpha", display="Coord-alpha", kind="lane", agent="fixture-alpha", cwd=Path("/base/alpha")
)


@pytest.mark.parametrize("environ, expected", [
    pytest.param({"CODETEAM_SESSION": "alpha"}, SESSION, id="names-session"),
    pytest.param({"CODETEAM_SESSION": "beta"}, None, id="no-session"),
    pytest.param({}, None, id="unset"),
    pytest.param({"CODETEAM_SESSION": ""}, None, id="empty"),
])
def test_team_session_key(environ: dict[str, str], expected: Session | None) -> None:
    assert team_session_key(FakeHookTeam([SESSION]), environ) is expected
