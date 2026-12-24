from collections.abc import Mapping

from dan.model.memory_levels import MEMORY_LEVELS


_Table = Mapping[str, Mapping[str, object]]
_RECORD_ACCESS = ("none", "read", "write")
_OWN_HANDOFF = ("none", "write", "write")
_NAMED_HANDOFF = ("none", "none", "read")


def _level(table: _Table, narrow: _Table | None, role: str, field: str, session: bool) -> int:
    row = table.get(role, {})
    if field == "handoff":
        restricted = row.get("handoff_session_only", False)
        if not isinstance(restricted, bool) or (restricted and not session):
            return 0
    rank = MEMORY_LEVELS[field]
    value = row.get(field)
    if not isinstance(value, str):
        return 0
    level = rank.get(value, 0)
    if narrow is None:
        return level
    limit = narrow.get(role, {}).get(field, value)
    return min(level, rank.get(limit, 0)) if isinstance(limit, str) else 0


def memory_access(
    table: _Table, role: str, kind: str, scope: str, *, own: bool = True,
    parent: str | None = None, narrow: _Table | None = None, session: bool = False,
) -> str:
    if kind == "handoff" and scope == "repo":
        field = "handoff"
        access = _OWN_HANDOFF if own else _NAMED_HANDOFF
    elif kind in ("decision", "milestone_status") and scope in ("repo", "central"):
        field = scope
        access = _RECORD_ACCESS
    else:
        return "none"

    level = _level(table, narrow, role, field, session)
    if parent is not None:
        level = min(level, _level(table, narrow, parent, field, True))
    return access[level]
