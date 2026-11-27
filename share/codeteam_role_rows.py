"""role_rows: every role's row of a manifest's `[roles]` table, with the defaults filled in.

The table maps a role to a row of optional `abbr`, `persona` and `name` (SPEC-roles-table §4). Each default role
(_DEFAULTS, SPEC §2) takes its default for every field its row leaves out, so a table that omits a role, or a
manifest with no table, gets the default row. Extra roles keep only the fields the table gives them.
Stdlib only.
"""
from collections.abc import Mapping

# role -> its default row; lane has no abbr because the lane's own name takes its place.
_DEFAULTS: dict[str, dict[str, str]] = {
    "designer": {"abbr": "dsr", "persona": "skippy"},
    "orchestrator": {"abbr": "orc", "persona": "sarc"},
    "integrator": {"abbr": "int", "persona": "nagatha"},
    "guard": {"abbr": "grd", "persona": "kong"},
    "publisher": {"abbr": "pub", "persona": "bilby"},
    "lane": {"persona": "simms"},
}


def role_rows(manifest: Mapping) -> dict[str, dict[str, str]]:
    """{role: row}: the default roles in _DEFAULTS order (lane included), then the table's extra roles in table
    order."""
    table = manifest.get("roles") or {}
    roles = list(_DEFAULTS) + [r for r in table if r not in _DEFAULTS]
    return {role: {**_DEFAULTS.get(role, {}), **table.get(role, {})} for role in roles}
