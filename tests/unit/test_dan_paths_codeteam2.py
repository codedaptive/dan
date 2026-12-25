# codechi:test zut
from pathlib import Path

from dan.paths.codeteam2 import CODETEAM2


def test_codeteam2():
    assert CODETEAM2 == Path(__file__).resolve().parents[2] / "v2" / "bin" / "codeteam2"
