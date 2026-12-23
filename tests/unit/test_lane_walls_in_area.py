# codechi:test zut
import pytest

from dan.paths.walls import Walls


@pytest.mark.parametrize("rel,owns,cli_owns,expected", [
    ("tests/test_x.py", ("tests/test_x.py",), ["tests"], True),
    ("tests/test_y.py", ("tests/test_x.py",), ["tests"], False),
    ("tests/test_new.py", ("tests/test_new.py",), ["tests"], True),
    ("tests/x", ("tests",), ["tests"], False),
    ("TESTS/test_x.py", ("tests/test_x.py",), ["tests"], False),
    ("tests/x", ("docs",), [" tests "], False),
], ids=["longer-own-entry", "not-listed", "new-file-same-answer", "equal-length-tie", "case-only-other",
        "other-owns-spaces"])
def test_in_area(rel, owns, cli_owns, expected):
    walls = Walls(lane="me", zone=".", owns=owns,
                  lanes={"me": {"path": "."}, "cli": {"path": ".", "owns": cli_owns}}, zone_docs={})
    assert walls.in_area(rel) is expected
