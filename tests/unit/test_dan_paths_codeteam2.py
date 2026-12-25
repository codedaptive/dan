# codechi:test zut
from pathlib import Path

import pytest

from dan.paths.codeteam2 import CODETEAM2
from dan.team.constants import CODETEAM2 as OLD_CODETEAM2


@pytest.mark.parametrize("actual, expected", [
    pytest.param(CODETEAM2.parts[-3:], ("v2", "bin", "codeteam2"), id="suffix"),
    pytest.param(CODETEAM2, OLD_CODETEAM2, id="old-value"),
    pytest.param(CODETEAM2, Path(__file__).resolve().parents[2] / "v2" / "bin" / "codeteam2", id="install-root"),
])
def test_codeteam2(actual, expected):
    assert isinstance(CODETEAM2, Path)
    assert actual == expected
