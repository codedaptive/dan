# codechi:test zut
from pathlib import Path

import pytest

from dan.adapters.hc.hc_socket_path import hc_socket_path


@pytest.mark.parametrize("environ,dirs,expected", [
    pytest.param({}, set(), None, id="no-session"),
    pytest.param({"HC_SESSION": ""}, set(), None, id="empty-session"),
    pytest.param({"HC_SOCKET": "/x/core.sock"}, set(), None, id="socket-without-session"),
    pytest.param({"HC_SESSION": "s", "HC_SOCKET": "/x/core.sock", "XDG_RUNTIME_DIR": "/run/u"},
                 set(), Path("/x/core.sock"), id="hc-socket"),
    pytest.param({"HC_SESSION": "s", "HC_SOCKET": "", "XDG_RUNTIME_DIR": "/run/u"},
                 set(), Path("/run/u/herdr-core/s.sock"), id="runtime-dir"),
    pytest.param({"HC_SESSION": "s", "XDG_RUNTIME_DIR": "/run/u"}, {Path("/run/user/501")},
                 Path("/run/u/herdr-core/s.sock"), id="runtime-dir-over-run-user"),
    pytest.param({"HC_SESSION": "s", "HC_SOCKET": "/x/core.sock"}, {Path("/run/user/501")},
                 Path("/x/core.sock"), id="hc-socket-over-run-user"),
    pytest.param({"HC_SESSION": "s", "XDG_RUNTIME_DIR": ""}, {Path("/run/user/501")},
                 Path("/run/user/501/herdr-core/s.sock"), id="run-user"),
    pytest.param({"HC_SESSION": "s", "XDG_STATE_HOME": "/st"}, {Path("/run/user/501/herdr-core")},
                 Path("/st/herdr-core/s/s.sock"), id="state-home"),
    pytest.param({"HC_SESSION": "s", "XDG_STATE_HOME": ""}, set(),
                 Path("/h/.local/state/herdr-core/s/s.sock"), id="home-state"),
])
def test_hc_socket_path(environ, dirs, expected):
    assert hc_socket_path(environ, Path("/h"), 501, lambda path: path in dirs) == expected
