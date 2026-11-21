import importlib
from pathlib import Path
import sys

import pytest


@pytest.fixture
def jj_env(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "share"))
    try:
        yield importlib.import_module("jj_env").jj_env
    finally:
        for name in ("jj_env", "team_jj_config", "jj_wrapper_main", "codeteam_jj"):
            sys.modules.pop(name, None)


@pytest.mark.parametrize("config, environ, home, expected_home", [
    pytest.param("land/jj-config.toml", {"PATH": "/bin", "JJ_CONFIG": "old", "XDG_CONFIG_HOME": "/old", "OTHER": "value"},
                 "jj-config-home", "land/jj-config-home", id="replace-inherited"),
    pytest.param("config.toml", {}, "another-home", "another-home", id="custom-home"),
])
def test_jj_env(jj_env, tmp_path, config, environ, home, expected_home):
    before = dict(environ)
    assert jj_env(tmp_path / config, environ, home) == {
        **before, "JJ_CONFIG": str(tmp_path / config), "XDG_CONFIG_HOME": str(tmp_path / expected_home),
    }
    assert environ == before
