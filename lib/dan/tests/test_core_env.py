# codechi:test zut
import pytest

from dan.adapters.hc.core_env import core_env


@pytest.mark.parametrize("session,environ,seat_env,expected", [
    pytest.param(
        "dan-team",
        {"HOME": "/home/test", "USER": "test", "LOGNAME": "login", "LANG": "en_US.UTF-8",
         "TMPDIR": "/tmp/test", "PATH": "/bin", "CLAUDE_CODE_TASK_LIST_ID": "tasks",
         "CLAUDE_CODE_ENTRYPOINT": "caller", "OTHER": "junk"},
        {},
        {"HOME": "/home/test", "USER": "test", "LOGNAME": "login", "LANG": "en_US.UTF-8",
         "TMPDIR": "/tmp/test", "PATH": "/bin", "HC_SESSION": "dan-team"},
        id="caller-allowlist",
    ),
    pytest.param(
        "dan-team", {"HOME": "/home/test", "PATH": "/bin",
                     "CODETEAM_CLAUDE_BIN": "/opt/claude-home/bin/claude", "OTHER": "junk"},
        {}, {"HOME": "/home/test", "PATH": "/bin", "CODETEAM_CLAUDE_BIN": "/opt/claude-home/bin/claude",
             "HC_SESSION": "dan-team"},
        id="launcher-kept",
    ),
    pytest.param(
        "dan-team", {"HOME": "/home/test", "CODETEAM_CLAUDE_BIN": ""},
        {}, {"HOME": "/home/test", "HC_SESSION": "dan-team"}, id="launcher-empty-absent",
    ),
    pytest.param(
        "dan-team", {"HOME": "/caller", "PATH": "/bin"},
        {"HOME": "/seat", "SHELL": "/bin/sh", "CUSTOM": "", "HC_SESSION": "seat-session"},
        {"HOME": "/seat", "PATH": "/bin", "SHELL": "/bin/sh", "CUSTOM": "",
         "HC_SESSION": "dan-team"},
        id="seat-env-and-session-precedence",
    ),
    pytest.param(
        "dan-team",
        {"HC_SESSION": "other", "XDG_RUNTIME_DIR": "/runtime", "XDG_STATE_HOME": "/state",
         "HC_SOCKET": "/socket"},
        {"XDG_RUNTIME_DIR": "/seat-runtime", "XDG_STATE_HOME": "/seat-state", "HC_SOCKET": "/seat-socket"},
        {"HC_SESSION": "dan-team", "XDG_RUNTIME_DIR": "/runtime", "XDG_STATE_HOME": "/state",
         "HC_SOCKET": "/socket"},
        id="caller-routing-precedence",
    ),
    pytest.param(
        "dan-team",
        {"HOME": "", "USER": "", "LOGNAME": "", "LANG": "", "TMPDIR": "", "PATH": "",
         "XDG_RUNTIME_DIR": "", "XDG_STATE_HOME": "", "HC_SOCKET": "", "HC_SESSION": "other"},
        {}, {"HC_SESSION": "dan-team"}, id="empty-values-dropped",
    ),
])
def test_core_env(session, environ, seat_env, expected):
    assert core_env(session, environ, seat_env) == expected
