# codechi:test zut
from pathlib import Path

import pytest

from dan.adapters.hc.socket_path import hc_socket_path
from dan.model.errors import TerminalError


@pytest.mark.parametrize("environ,expected,raises", [
    pytest.param({}, None, False, id="no-session"),
    pytest.param({"HC_SESSION": ""}, None, False, id="empty-session"),
    pytest.param({"HC_SESSION": "s", "XDG_RUNTIME_DIR": "/run/u"},
                 Path("/run/u/herdr-core/s.sock"), False, id="session"),
    pytest.param({"HC_SESSION": "s"}, None, True, id="runtime-dir-missing"),
    pytest.param({"HC_SESSION": "s", "XDG_RUNTIME_DIR": ""}, None, True, id="runtime-dir-empty"),
])
def test_hc_socket_path(environ, expected, raises):
    if raises:
        with pytest.raises(TerminalError) as error:
            hc_socket_path(environ)
        assert error.value.kind == "runtime_dir_unset"
    else:
        assert hc_socket_path(environ) == expected
