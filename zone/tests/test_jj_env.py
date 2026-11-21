from jj_env import jj_env
import pytest


@pytest.mark.parametrize("config, environ, home, expected_home", [
    pytest.param("land/jj-config.toml", {"PATH": "/bin", "JJ_CONFIG": "old", "XDG_CONFIG_HOME": "/old", "OTHER": "value"},
                 "jj-config-home", "land/jj-config-home", id="replace-inherited"),
    pytest.param("config.toml", {}, "another-home", "another-home", id="custom-home"),
])
def test_jj_env(tmp_path, config, environ, home, expected_home):
    before = dict(environ)
    assert jj_env(tmp_path / config, environ, home) == {
        **before, "JJ_CONFIG": str(tmp_path / config), "XDG_CONFIG_HOME": str(tmp_path / expected_home),
    }
    assert environ == before
