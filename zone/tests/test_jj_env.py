from jj_env import jj_env


def test_jj_env(tmp_path):
    environ = {"PATH": "/bin", "JJ_CONFIG": "old", "XDG_CONFIG_HOME": "/old", "OTHER": "value"}
    before = dict(environ)
    assert jj_env(tmp_path / "land/jj-config.toml", environ, "jj-config-home") == {
        **before, "JJ_CONFIG": str(tmp_path / "land/jj-config.toml"),
        "XDG_CONFIG_HOME": str(tmp_path / "land/jj-config-home"),
    }
    assert environ == before
