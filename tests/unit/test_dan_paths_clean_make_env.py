# codechi:test zut
import pytest

from dan.paths.clean_make_env import clean_make_env


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        (
            {"MAKEFILES": "files", "CODETEAM_HOME": "team", "PATH": "/bin", "HOME": "/home", "MAKEFLAGS": "-j4"},
            {"PATH": "/bin", "HOME": "/home", "MAKEFLAGS": "-j4"},
        ),
        ({"PATH": "/bin", "HOME": "/home"}, {"PATH": "/bin", "HOME": "/home"}),
        ({}, {}),
        ({"MAKEFILES": "files", "PATH": "/bin"}, {"PATH": "/bin"}),
        ({"CODETEAM_HOME": "team", "HOME": "/home"}, {"HOME": "/home"}),
    ],
)
def test_clean_make_env(env, expected):
    before = env.copy()
    result = clean_make_env(env)
    assert isinstance(result, dict)
    assert result == expected
    assert env == before
    assert result is not env
