# codechi:test zut
import pytest

from dan.hooks.zone_guard.overlap_words import overlap_words
from dan.paths.walls import Walls


@pytest.mark.parametrize("walls,rel,owner,expected", [
    pytest.param(
        Walls(lane="cli", zone=".", owns=("tests",),
              lanes={"cli": {"path": ".", "owns": ["tests"]},
                     "docs": {"path": ".", "owns": ["docs"]}},
              zone_docs={}, orchestrator_owns=("tests/test_x.py",)),
        "tests/test_x.py", "orchestrator",
        ": its entry `tests/test_x.py` wins over the cli lane's owns entry `tests`, "
        "since orchestrator_owns comes before a lane's owns",
        id="orchestrator-winner",
    ),
    pytest.param(
        Walls(lane="me", zone="hooks", owns=(), lanes={"me": {"path": "hooks"}},
              zone_docs={}, orchestrator_owns=("hooks/x.py",)),
        "hooks/x.py", "orchestrator",
        ": its entry `hooks/x.py` wins over the me lane's zone folder `hooks`, "
        "since orchestrator_owns comes before a lane's zone folder",
        id="orchestrator-over-zone-folder",
    ),
    pytest.param(
        Walls(lane="me", zone=".", owns=("tests",),
              lanes={"me": {"path": ".", "owns": ["tests"]},
                     "cli": {"path": ".", "owns": ["tests/test_x.py"]}}, zone_docs={}),
        "tests/test_x.py", "cli",
        ": its entry `tests/test_x.py` wins over the me lane's owns entry `tests`",
        id="lane-winner",
    ),
    pytest.param(
        Walls(lane="me", zone=".", owns=("tests",),
              lanes={"me": {"path": ".", "owns": ["tests"]},
                     "cli": {"path": ".", "owns": ["docs"]}}, zone_docs={}),
        "tests/test_x.py", "cli", "", id="no-winner",
    ),
    pytest.param(
        Walls(lane="me", zone=".", owns=("tests/sub",),
              lanes={"me": {"path": ".", "owns": ["tests/sub"]},
                     "cli": {"path": ".", "owns": ["tests"]},
                     "docs": {"path": ".", "owns": ["tests/sub/x.py"]}}, zone_docs={}),
        "tests/sub/x.py", "cli",
        ": the docs lane's entry `tests/sub/x.py` wins over the me lane's owns entry `tests/sub`",
        id="longer-entry-of-a-later-lane",
    ),
])
def test_overlap_words(walls, rel, owner, expected):
    assert overlap_words(walls, rel, owner) == expected
