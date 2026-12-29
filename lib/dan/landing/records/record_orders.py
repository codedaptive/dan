from collections.abc import Sequence

from dan.landing.records.append_shadow_rows import append_shadow_rows
from dan.landing.records.result_at import result_at
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


_BAD_ROW = (OSError, ValueError, KeyError, TypeError)


def record_orders(
    ports: LandingPorts, team: Team, scope: str, name: str, revision: str, orders: Sequence[str]
) -> None:
    if not orders:
        return
    try:
        row = result_at(ports, team, scope, name, revision)
        if row is None:
            return
        result = PolicyResult(**{**row, "evidence": tuple(row["evidence"])})
    except _BAD_ROW as error:
        for order in orders:
            _record_fault(ports, team, order, scope, name, revision, PolicyFault("bad-results", str(error)))
        return
    for order in orders:
        try:
            ports.promotion.record_result(order, result)
        except PolicyFault as fault:
            _record_fault(ports, team, order, scope, name, revision, fault)
        except _BAD_ROW as error:
            _record_fault(ports, team, order, scope, name, revision, PolicyFault("bad-results", str(error)))


def _record_fault(
    ports: LandingPorts, team: Team, order: str, scope: str, name: str, revision: str, fault: PolicyFault
) -> None:
    append_shadow_rows(ports, team, [{"kind": "record", "order": order, "name": name, "revision": revision,
                                      "scope": scope, "at": None,
                                      "reasons": {"fault": fault.outcome, "detail": fault.detail}}])
