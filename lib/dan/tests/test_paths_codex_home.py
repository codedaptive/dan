# codechi:test zut
from pathlib import Path

import pytest

from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.paths.codex_home import codex_home


@pytest.mark.parametrize("environ,expected", [
    pytest.param({"CODEX_HOME": "/teams/toy/codex"}, Path("/teams/toy/codex"), id="absolute"),
    pytest.param({"CODEX_HOME": "~/x"}, Path("/HOME/x"), id="expanded"),
])
def test_codex_home(environ, expected):
    assert codex_home(environ, lambda path: path.replace("~", "/HOME", 1) if path.startswith("~") else path) == expected


@pytest.mark.parametrize("environ", [
    pytest.param({}, id="default"),
    pytest.param({"CODEX_HOME": ""}, id="empty"),
    pytest.param({"CODEX_HOME": "  "}, id="blank"),
    pytest.param({"CCDAN_CODEX_HOME": "/y"}, id="prefixed-ignored"),
])
def test_codex_home_refused(environ):
    with pytest.raises(CodexLaunchRefused) as exc:
        codex_home(environ, lambda path: path)
    assert exc.value.reason == "codex-home-unset"
    assert exc.value.detail == "CODEX_HOME"
