# codechi:test zut
import pytest

from dan.team.team_session_key import team_session_key


@pytest.mark.parametrize("environ", [
    pytest.param({}, id="unset"),
    pytest.param({"CODETEAM_SESSION": ""}, id="empty"),
])
def test_team_session_key(environ):
    assert team_session_key(None, environ) is None
