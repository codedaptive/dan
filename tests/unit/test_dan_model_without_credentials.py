# codechi:test zut
import pytest

from dan.model.without_credentials import without_credentials


@pytest.mark.parametrize("remote, expected", [
    pytest.param("https://user:pw@github.com/o/r.git", "https://github.com/o/r.git", id="https-user-password"),
    pytest.param("https://tok@host/r", "https://host/r", id="https-token"),
    pytest.param("git@github.com:o/r.git", "git@github.com:o/r.git", id="scp-remote"),
    pytest.param("origin", "origin", id="remote-name"),
    pytest.param("https://host/r@x", "https://host/r@x", id="at-in-path"),
])
def test_without_credentials(remote, expected):
    assert without_credentials(remote) == expected
