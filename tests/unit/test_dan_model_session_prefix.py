# codechi:test zut
import importlib

import pytest


@pytest.mark.parametrize("env", [
    pytest.param({}, id="no-prefix-env"),
    pytest.param({"CCDAN_HOME": "/tmp/ccdan"}, id="ccdan-home-set"),
    pytest.param({"CODETEAM_HOME": "/tmp/codeteam"}, id="codeteam-home-set"),
])
def test_session_prefix(monkeypatch, env):
    for key in ("CCDAN_HOME", "CODETEAM_HOME"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    module = importlib.import_module("dan.model.session_prefix")
    assert importlib.reload(module).SESSION_PREFIX == "CODETEAM_"
