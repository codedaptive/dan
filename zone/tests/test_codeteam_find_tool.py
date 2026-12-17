# codechi:test zut
import pytest

from dan.paths.lane import find_tool


@pytest.mark.parametrize(
    "hits, home_available, expected",
    [
        pytest.param({None: "/usr/bin/tm", "/fakehome/.local/bin": "/fakehome/.local/bin/tm"}, True,
                     ("/usr/bin/tm", ("PATH", "/fakehome/.local/bin")), id="path-first"),
        pytest.param({"/fakehome/.local/bin": "/fakehome/.local/bin/tm"}, True,
                     ("/fakehome/.local/bin/tm", ("PATH", "/fakehome/.local/bin")), id="local-bin"),
        pytest.param({}, True, (None, ("PATH", "/fakehome/.local/bin")), id="not-found"),
        pytest.param({"~/.local/bin": "~/.local/bin/tm"}, False,
                     (None, ("PATH", "~/.local/bin (not searched: no home known)")), id="home-unavailable"),
        pytest.param({None: "/usr/bin/tm", "~/.local/bin": "~/.local/bin/tm"}, False,
                     ("/usr/bin/tm", ("PATH", "~/.local/bin (not searched: no home known)")),
                     id="home-unavailable-on-path"),
    ],
)
def test_find_tool(hits, home_available, expected):
    folder = "/fakehome/.local/bin" if home_available else "~/.local/bin"
    assert find_tool("cctao", which=lambda name, path=None: hits.get(path) if name == "cctao" else None,
                     local_bin=folder) == expected
