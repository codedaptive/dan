# codechi:test zut
import pytest

from dan.paths.walls import Walls


@pytest.mark.parametrize("rel,owns,expected", [
    ("tests/test_x.py", ("tests/test_x.py",), True),
    ("tests/test_y.py", ("tests/test_x.py",), False),
    ("tests/test_new.py", ("tests/test_new.py",), True),
    ("tests/x", ("tests",), False),
    ("TESTS/test_x.py", ("tests/test_x.py",), False),
], ids=["longer-own-entry", "not-listed", "new-file-same-answer", "equal-length-tie", "case-only-other"])
def test_in_area(rel, owns, expected):
    walls = Walls(lane="me", zone=".", owns=owns,
                  lanes={"me": {"path": "."}, "cli": {"path": ".", "owns": ["tests"]}}, zone_docs={})
    assert walls.in_area(rel) is expected
