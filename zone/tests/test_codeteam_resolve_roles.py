"""Role and name resolution from a manifest."""
import pytest

from codeteam_resolve_roles import resolve_roles


ROLE_ROWS = {
    "no-roles-table": (
        {}, "ccvcslib", ["shared"],
        [
            {"role": "designer", "name": "ccvcslib-dsr"},
            {"role": "orchestrator", "name": "ccvcslib-orc"},
            {"role": "integrator", "name": "ccvcslib-int"},
            {"role": "guard", "name": "ccvcslib-grd"},
            {"role": "publisher", "name": "ccvcslib-pub"},
            {"role": "lane", "name": "ccvcslib-shared", "lane": "shared"},
        ],
    ),
    "moot-legacy-table": (
        {"roles": {
            "designer": {"name": "Designer-Moot"},
            "orchestrator": {"name": "Orc-Moot"},
            "integrator": {"name": "Nagatha"},
            "guard": {"name": "Kong"},
            # The publisher row carries moot's Backporter.
            "publisher": {"name": "Backporter"},
            "security": {"abbr": "sec", "name": "Perkins"},
            "lane": {"name": "Coord-{lane}"},
        }}, "moot", ["PersistenceKit"],
        [
            {"role": "designer", "name": "Designer-Moot"},
            {"role": "orchestrator", "name": "Orc-Moot"},
            {"role": "integrator", "name": "Nagatha"},
            {"role": "guard", "name": "Kong"},
            {"role": "publisher", "name": "Backporter"},
            {"role": "security", "name": "Perkins"},
            {"role": "lane", "name": "Coord-PersistenceKit", "lane": "PersistenceKit"},
        ],
    ),
    "table-omits-default-role": (
        {"roles": {"orchestrator": {"abbr": "orc", "name": "Orc-X"}}}, "x", [],
        [
            {"role": "designer", "name": "x-dsr"},
            {"role": "orchestrator", "name": "Orc-X"},
            {"role": "integrator", "name": "x-int"},
            {"role": "guard", "name": "x-grd"},
            {"role": "publisher", "name": "x-pub"},
        ],
    ),
    "extra-role-without-persona": (
        {"roles": {"security": {"abbr": "sec"}}}, "x", [],
        [
            {"role": "designer", "name": "x-dsr"},
            {"role": "orchestrator", "name": "x-orc"},
            {"role": "integrator", "name": "x-int"},
            {"role": "guard", "name": "x-grd"},
            {"role": "publisher", "name": "x-pub"},
            {"role": "security", "name": "x-sec"},
        ],
    ),
    "lane-pattern": (
        {"roles": {"lane": {"name": "lead-{lane}-coord"}}}, "x", ["a", "b"],
        [
            {"role": "designer", "name": "x-dsr"},
            {"role": "orchestrator", "name": "x-orc"},
            {"role": "integrator", "name": "x-int"},
            {"role": "guard", "name": "x-grd"},
            {"role": "publisher", "name": "x-pub"},
            {"role": "lane", "name": "lead-a-coord", "lane": "a"},
            {"role": "lane", "name": "lead-b-coord", "lane": "b"},
        ],
    ),
}


@pytest.mark.parametrize("manifest, team_id, lanes, expected", ROLE_ROWS.values(), ids=ROLE_ROWS)
def test_resolve_roles(manifest, team_id, lanes, expected):
    assert resolve_roles(manifest, team_id, lanes) == expected
