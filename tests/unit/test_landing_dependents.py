# codechi:test zut
"""Reach is computed from owned paths, even for an interface outside those paths."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.landing.docs_pass import assessment
from dan.testing.landing_folders import memory


def told(zones, recorded, reached, open_zones=()):
    ports = memory()
    root = ports.here.parent
    for z in zones:
        ports.files.ensure_folder(root / "workcrews" / z)
    team = SimpleNamespace(zones=zones, root=root, repo=str(root), lab=False)
    rec = {"zone": "A", "wo": "iface", "reach": recorded, "tree": str(root / "gone")}
    with (
        patch.object(assessment, "reach", return_value=reached) as reach,
        patch.object(ports.open_orders, "open_records", return_value=[(None, {"zone": z}) for z in open_zones]),
    ):
        assessment.tell_dependents(ports, team, rec, "abc1234567", ["docs/reference/A_INTERFACE.md"])
    lines = sorted(
        z for z in zones if ports.files.exists(root / "workcrews" / z / "ledger" / "reports" / "dependency-changes.md")
    )
    return lines, (reach.call_args.args[-1] if reach.called else None)


@pytest.mark.parametrize(
    "zones,recorded,reached,open_zones,part,expected",
    [
        pytest.param(
            {"A": ["packages/A"], "B": ["packages/B"], "C": ["packages/C"]},
            [],
            ["A", "B"],
            (),
            None,
            (["B"], ["packages/A"]),
            id="dependent",
        ),
        pytest.param({"A": ["packages/A"], "B": ["packages/B"]}, [], ["A", "B"], ["B"], 0, [], id="open-order"),
        pytest.param(
            {"A": ["packages/A", "tools/*.py"], "B": ["packages/B"]},
            [],
            ["A", "B"],
            (),
            1,
            ["packages/A"],
            id="exclude-globs",
        ),
        pytest.param(
            {"A": ["tools/*.py"], "B": ["packages/B"], "C": ["packages/C"]},
            ["A", "C"],
            ["B"],
            (),
            None,
            (["C"], None),
            id="only-globs",
        ),
    ],
)
def test_tell_dependents(zones, recorded, reached, open_zones, part, expected):
    result = told(zones, recorded, reached, open_zones)
    assert (result if part is None else result[part]) == expected
