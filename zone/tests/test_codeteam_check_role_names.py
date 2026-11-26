"""Reject role tables whose sessions would collide."""
import pytest

from codeteam_check_role_names import check_role_names
from codeteam_roles_table_error import RolesTableError


NAME_ROWS = {
    "good-defaults": ({}, "ccvcslib", ["shared"], None),
    "two-rows-one-name": (
        {"roles": {"designer": {"name": "Same"}, "guard": {"name": "Same"}}},
        "x", [], "Same",
    ),
    "lane-equals-abbr": (
        {"roles": {"lane": {"name": "Coord-{lane}"}}}, "x", ["orc"],
        "lane orc equals the abbr of roles.orchestrator",
    ),
    "lane-pattern-without-placeholder-two-lanes": (
        {"roles": {"lane": {"name": "Coord"}}}, "x", ["a", "b"], "Coord",
    ),
    "case-insensitive-clash": (
        {"roles": {"designer": {"name": "Orc-Moot"}, "orchestrator": {"name": "orc-moot"}}},
        "moot", [], "(?i)orc-moot",
    ),
    "extra-row-without-abbr-or-name": ({"roles": {"security": {"persona": "perkins"}}}, "x", [], "roles.security"),
}


@pytest.mark.parametrize("manifest, team_id, lanes, clash", NAME_ROWS.values(), ids=NAME_ROWS)
def test_check_role_names(manifest, team_id, lanes, clash):
    if clash is None:
        assert check_role_names(manifest, team_id, lanes) is None
    else:
        with pytest.raises(RolesTableError, match=clash):
            check_role_names(manifest, team_id, lanes)
