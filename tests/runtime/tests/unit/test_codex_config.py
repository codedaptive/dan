# codechi:test zut
from pathlib import Path

import pytest

from dan.runtime.init.codex_config import codex_config


@pytest.mark.parametrize("original,approved,projects,expected", [
    pytest.param(
        b'model = "example"\n',
        b'[hooks.state."ccdan@dan-alpha:one"]\ntrusted = true\n',
        [Path("/team root")],
        b'model = "example"\n'
        b'[hooks]\n[hooks.state]\n[hooks.state."ccdan@dan-alpha:one"]\ntrusted = true\n'
        b'[projects]\n[projects."/team root"]\ntrust_level = "trusted"\n',
        id="literal-config-bytes",
    ),
])
def test_codex_config(original, approved, projects, expected):
    assert codex_config(original, approved, "alpha", projects) == expected
