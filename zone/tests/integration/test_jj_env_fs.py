import importlib
from pathlib import Path
import os
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def jj_env(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share"))
    try:
        yield importlib.import_module("jj_env").jj_env
    finally:
        for name in ("jj_env", "team_jj_config", "jj_wrapper_main", "codeteam_jj"):
            sys.modules.pop(name, None)


def test_relative_config_keeps_relative_jj_config_and_absolute_xdg(jj_env, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    environ = {"PATH": "/bin"}
    assert jj_env("land/jj-config.toml", environ, "jj-config-home") == {
        "PATH": "/bin", "JJ_CONFIG": "land/jj-config.toml",
        "XDG_CONFIG_HOME": str(tmp_path / "land" / "jj-config-home"),
    }
    assert environ == {"PATH": "/bin"}
