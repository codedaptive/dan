"""check_role_names: refuse a manifest's `[roles]` table that would give two sessions one name.

Resolves the table with resolve_roles, whose RolesTableError passes through, then refuses a lane named like any
row's abbr (a default's or the table's, read from role_rows) and two sessions whose names are equal ignoring case:
readers lowercase names, so `Orc-Moot` and `orc-moot` clash although resolve_roles keeps each as written. The rule
that no two sessions share a name is SPEC-roles-table §4.5.
Stdlib only.
"""
from collections.abc import Mapping, Sequence

from codeteam_resolve_roles import resolve_roles
from codeteam_role_rows import role_rows
from codeteam_roles_table_error import RolesTableError


def check_role_names(manifest: Mapping, team_id: str, lanes: Sequence[str]) -> None:
    """Raise RolesTableError when the table's sessions cannot each have a name of their own; None otherwise."""
    sessions = resolve_roles(manifest, team_id, lanes)
    abbrs = {row["abbr"]: role for role, row in role_rows(manifest).items() if role != "lane" and "abbr" in row}
    for lane in lanes:
        if lane in abbrs:
            raise RolesTableError(f"lane {lane} equals the abbr of roles.{abbrs[lane]}")
    seen = {}
    for session in sessions:
        label = f"lane {session['lane']}" if "lane" in session else f"roles.{session['role']}"
        key = session["name"].lower()
        if key in seen:
            raise RolesTableError(f"two sessions named {session['name']}: {seen[key]} and {label}")
        seen[key] = label
