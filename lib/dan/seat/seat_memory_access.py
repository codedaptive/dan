from collections.abc import Mapping

from dan.model.memory_access import memory_access
from dan.model.session_key import session_key
from dan.ports.memory_catalog import MemoryCatalog
from dan.ports.seat_roles import SeatRoles


def _agent_role(agent: str, table: Mapping[str, Mapping[str, object]]) -> str | None:
    if agent in table:
        return agent
    base, separator, number = agent.rpartition("-")
    if separator and number.isdecimal() and base in table:
        return base
    return None


def seat_memory_access(
    roles: SeatRoles, catalog: MemoryCatalog, environ: Mapping[str, str], kind: str, scope: str,
    *, target: str | None = None, agent: str | None = None,
) -> str:
    seat = session_key(environ)
    if seat is None:
        return "none"
    role = roles.role(seat)
    if role is None:
        return "none"
    if target is None:
        target = seat
    own = target == seat
    if not own and roles.role(target) is None:
        return "none"
    table = catalog.memory_access()
    narrow = {role: roles.narrowing(seat)}
    if agent is None:
        return memory_access(table, role, kind, scope, own=own, narrow=narrow, session=True)
    agent_role = _agent_role(agent, table)
    if agent_role is None:
        return "none"
    return memory_access(table, agent_role, kind, scope, own=own, parent=role, narrow=narrow, session=False)
