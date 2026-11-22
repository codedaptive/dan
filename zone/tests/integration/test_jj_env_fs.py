import os

import pytest

from jj_env import jj_env


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_relative_config_keeps_relative_jj_config_and_absolute_xdg(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    environ = {"PATH": "/bin"}
    assert jj_env("land/jj-config.toml", environ, "jj-config-home") == {
        "PATH": "/bin", "JJ_CONFIG": "land/jj-config.toml",
        "XDG_CONFIG_HOME": str(tmp_path / "land" / "jj-config-home"),
    }
    assert environ == {"PATH": "/bin"}
