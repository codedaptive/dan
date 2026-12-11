"""roles_table_error: the error a manifest's `[roles]` table raises when it cannot be turned into sessions.

Raised by resolve_roles for a row with neither abbr nor name or with no persona, and by check_role_names for a
table whose sessions would share a name or whose lane is named like an abbr. A ValueError, since the table is bad input.
Stdlib only.
"""


class RolesTableError(ValueError):
    """A `[roles]` table that cannot be turned into sessions: a row with neither abbr nor name, a row with no
    persona, two sessions that would share a name, or a lane named like an abbr."""
