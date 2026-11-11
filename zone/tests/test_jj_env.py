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


def test_environment_replaces_inherited_values_without_mutation(jj_env, tmp_path):
    environ = {"PATH": "/bin", "JJ_CONFIG": "old", "XDG_CONFIG_HOME": "/old", "OTHER": "value"}
    before = dict(environ)
    result = jj_env(tmp_path / "land" / "jj-config.toml", environ, "jj-config-home")
    assert result == {**before, "JJ_CONFIG": str(tmp_path / "land" / "jj-config.toml"),
                      "XDG_CONFIG_HOME": str(tmp_path / "land" / "jj-config-home")}
    assert environ == before


def test_relative_config_keeps_relative_jj_config_and_absolute_xdg(jj_env, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    environ = {"PATH": "/bin"}
    assert jj_env("land/jj-config.toml", environ, "jj-config-home") == {
        "PATH": "/bin", "JJ_CONFIG": "land/jj-config.toml",
        "XDG_CONFIG_HOME": str(tmp_path / "land" / "jj-config-home"),
    }
    assert environ == {"PATH": "/bin"}


def test_config_home_argument_is_used(jj_env, tmp_path):
    assert jj_env(tmp_path / "config.toml", {}, "another-home") == {
        "JJ_CONFIG": str(tmp_path / "config.toml"),
        "XDG_CONFIG_HOME": str(tmp_path / "another-home"),
    }
