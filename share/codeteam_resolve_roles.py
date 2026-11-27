"""resolve_roles: every session a manifest's `[roles]` table gives, with its role, name and persona.

The rows come from role_rows (the defaults filled in from the table). A session is called the row's `name` exactly
as written, else `<team>-<abbr>`. The `lane` row gives one session per lane: its `name` is a pattern in which
`{lane}` is replaced by the lane's name, else `<team>-<lane>`.
Stdlib only.
"""
from collections.abc import Mapping, Sequence

from codeteam_role_rows import role_rows
from codeteam_roles_table_error import RolesTableError


def resolve_roles(manifest: Mapping, team_id: str, lanes: Sequence[str]) -> list[dict[str, str]]:
    """One {"role", "name", "persona"} per session (lane sessions add "lane"): the default roles, then the
    table's extra roles in table order, then one lane session per lane in the order given.

    Raises RolesTableError for an extra role with neither abbr nor name, or with no persona.
    """
    rows = role_rows(manifest)
    sessions = []
    for role, row in rows.items():
        if role == "lane":
            continue
        if "abbr" not in row and "name" not in row:
            raise RolesTableError(f"roles.{role}: no abbr and no name")
        if "persona" not in row:
            raise RolesTableError(f"roles.{role}: no persona")
        name = row["name"] if "name" in row else f"{team_id}-{row['abbr']}"
        sessions.append({"role": role, "name": name, "persona": row["persona"]})
    lane_row = rows["lane"]
    for lane in lanes:
        # str.replace, not str.format: a pattern's other braces are kept as written.
        name = lane_row["name"].replace("{lane}", lane) if "name" in lane_row else f"{team_id}-{lane}"
        sessions.append({"role": "lane", "name": name, "persona": lane_row["persona"], "lane": lane})
    return sessions
