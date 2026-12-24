# codechi:test zut
from pathlib import Path

import pytest

from dan.paths.codex_home import codex_home


@pytest.mark.parametrize("environ,expected", [
    pytest.param({}, Path("/HOME/.codex"), id="default"),
    pytest.param({"CODEX_HOME": "/teams/toy/codex"}, Path("/teams/toy/codex"), id="absolute"),
    pytest.param({"CODEX_HOME": "~/x"}, Path("/HOME/x"), id="expanded"),
    pytest.param({"CODEX_HOME": "  "}, Path("/HOME/.codex"), id="blank"),
    pytest.param({"CCDAN_CODEX_HOME": "/y"}, Path("/HOME/.codex"), id="prefixed-ignored"),
])
def test_codex_home(environ, expected):
    assert codex_home(environ, lambda path: path.replace("~", "/HOME", 1) if path.startswith("~") else path) == expected
