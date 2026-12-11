from unittest.mock import Mock

import pytest

from codeteam_find_tool import find_tool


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
def test_find_tool(monkeypatch, hits, home_available, expected):
    if home_available:
        monkeypatch.setenv("HOME", "/fakehome")
    else:
        monkeypatch.delenv("HOME", raising=False)
        monkeypatch.setattr("pwd.getpwuid", Mock(side_effect=KeyError))
    monkeypatch.setattr("shutil.which", lambda name, path=None: hits.get(path) if name == "cctao" else None)
    assert find_tool("cctao") == expected
