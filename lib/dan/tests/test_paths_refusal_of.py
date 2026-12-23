# codechi:test zut
import pytest

from dan.paths.refusal import ORCHESTRATOR, Refusal
from dan.paths.refusal_of import refusal_of
from dan.paths.walls import Walls, refused_by


@pytest.mark.parametrize("rel,walls_kwargs,owner,step", [
    pytest.param(
        "bin/x/y",
        dict(lane="me", zone="me", owns=(), lanes={"me": {"path": "me"}},
             zone_docs={}, orchestrator_owns=("bin/x",)),
        "orchestrator", "orchestrator_owns", id="orchestrator-owns",
    ),
    pytest.param(
        "docs/reference/CLI_SPEC.md",
        dict(lane="me", zone="me", owns=(),
             lanes={"me": {"path": "me"}, "cli": {"path": "cli"}}, zone_docs={}),
        "cli", "reference doc", id="reference-doc-lane",
    ),
    pytest.param(
        "docs/reference/INSTALLER_SPEC.md",
        dict(lane="me", zone="me", owns=(), lanes={"me": {"path": "me"}},
             zone_docs={"INSTALLER": "apps/installer"}),
        "orchestrator", "reference doc", id="reference-doc-zone-docs-no-lane",
    ),
    pytest.param(
        "a/b/c",
        dict(lane="W", zone=".", owns=("a/b",),
             lanes={"X": {"path": "x", "owns": ["a"]},
                    "W": {"path": ".", "owns": ["a/b"]},
                    "Z": {"path": "z", "owns": ["a/b"]}}, zone_docs={}),
        "X", "longer entry", id="longer-entry-shorter-owner",
    ),
    pytest.param(
        "tests/x",
        dict(lane="me", zone=".", owns=("tests",),
             lanes={"me": {"path": "."}, "cli": {"path": ".", "owns": ["tests"]}}, zone_docs={}),
        "cli", "longer entry", id="walled-equal-length-tie",
    ),
    pytest.param(
        "lib/x",
        dict(lane="me", zone="me", owns=(),
             lanes={"me": {"path": "me"}, "a": {"path": "lib"}, "b": {"path": "lib"}}, zone_docs={}),
        "a", "team order", id="team-order-two-exact",
    ),
    pytest.param(
        "V2/x",
        dict(lane="me", zone="me", owns=(),
             lanes={"me": {"path": "me"}, "v2": {"path": "v2"}}, zone_docs={}),
        "v2", "case-fold", id="case-fold",
    ),
    pytest.param(
        "other/x",
        dict(lane="me", zone="me", owns=(), lanes={"me": {"path": "me"}}, zone_docs={}),
        "orchestrator", "no owner", id="no-owner",
    ),
    pytest.param(
        "me/x",
        dict(lane="me", zone="me", owns=(), lanes={"me": {"path": "me"}}, zone_docs={}),
        None, None, id="allowed",
    ),
])
def test_refusal_of(rel, walls_kwargs, owner, step):
    walls = Walls(**walls_kwargs)
    assert ORCHESTRATOR == "orchestrator"
    assert refusal_of(rel, walls) == (None if owner is None else Refusal(owner, step))
    assert refused_by(rel, walls) == owner
