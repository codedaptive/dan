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


@pytest.mark.parametrize("rel,owns,others,prefer,expected", [
    ("src/a.py", ("src",), {"cli": ["tests"]}, None, None),
    ("tests/x/y.py", ("tests",), {"cli": ["tests/x"]}, None, ("cli", "tests/x")),
    ("tests/x", ("tests",), {"cli": ["tests"]}, None, ("cli", "tests")),
    ("tests/test_x.py", ("tests/test_x.py",), {"cli": ["tests"]}, None, None),
    ("docs/Tests/a", ("docs",), {"cli": ["docs/tests"]}, None, ("cli", "docs/tests")),
    ("tests/x", ("docs",), {"cli": ["tests"]}, None, ("cli", "tests")),
    ("tests/x", (), {"cli": ["tests"], "ops": ["tests"]}, "ops", ("ops", "tests")),
    ("tests/x", (), {"ops": ["tests"], "cli": ["tests"]}, "cli", ("cli", "tests")),
    ("tests/x", (), {"ops": ["tests"], "cli": ["tests/x"]}, "ops", ("cli", "tests/x")),
], ids=["no-winner", "other-longer", "equal-length-wins", "other-shorter", "case-only-match", "no-own-entry",
        "tie-prefers-named", "tie-prefers-named-first-listed-other", "longer-beats-named"])
def test_winner(rel, owns, others, prefer, expected):
    lanes = {"me": {"path": "."}, **{n: {"path": ".", "owns": o} for n, o in others.items()}}
    walls = Walls(lane="me", zone=".", owns=owns, lanes=lanes, zone_docs={})
    assert walls.winner(rel, prefer=prefer) == expected
