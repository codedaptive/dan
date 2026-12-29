import json
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from dan.landing.records.lines import read_rows
from dan.landing.records.result_at import result_at
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.model.promotion import Evaluation
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.promotion.policy import policy


_BAD_ROW = (OSError, ValueError, KeyError, TypeError)


def policy_shadow(
    ports: LandingPorts, team: Team, transition: str, parent: str, revision: str, scope: str, site: str,
    orders: Sequence[str] = (),
) -> Callable[[bool | None], None]:
    try:
        try:
            results = read_rows(ports.files, team.root / "results" / f"{scope}.jsonl", missing_ok=True)
        except (OSError, ValueError) as error:
            raise PolicyFault("bad-results", str(error)) from error
        answer = _evaluate_orders(ports, team, transition, parent, revision, scope, results, orders)
        eligible = answer.eligible
        reasons = {"missing": answer.missing, "failed": answer.failed, "held": answer.held, "stale": answer.stale,
                   "alternatives": answer.reasons}
    except PolicyFault as fault:
        eligible, reasons = None, {"fault": fault.outcome, "detail": fault.detail}

    def record(today: bool | None) -> None:
        agreed = None if eligible is None or today is None else eligible == bool(today)
        at = _now(ports)
        rows = []
        if eligible is None or agreed is False:
            rows.append({"transition": transition, "revision": revision, "scope": scope,
                         "today": None if today is None else bool(today), "evaluate": eligible, "reasons": reasons,
                         "at": at})
        rows.append({"kind": "run", "site": site, "transition": transition, "revision": revision, "scope": scope,
                     "at": at, "agreed": agreed})
        _append_rows(ports, team, rows)

    return record


def _evaluate_orders(
    ports: LandingPorts, team: Team, transition: str, parent: str, revision: str, scope: str, results: list[dict],
    orders: Sequence[str],
) -> Evaluation:
    rules = policy(team.integration, team.m.get("base", "main"))
    answers, faults = [], []
    for order in orders or (None,):
        try:
            answers.append(
                ports.promotion.evaluate(transition, parent, revision, scope, rules, results, order=order))
        except PolicyFault as fault:
            faults.append(fault)
        except OSError as error:
            faults.append(PolicyFault("io-error", str(error)))
    if faults:
        raise faults[0]
    return next((each for each in answers if not each.eligible), answers[0])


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
    _append_rows(ports, team, [{"kind": "record", "order": order, "name": name, "revision": revision, "scope": scope,
                                "at": _now(ports), "reasons": {"fault": fault.outcome, "detail": fault.detail}}])


def _now(ports: LandingPorts) -> str:
    return datetime.fromtimestamp(ports.clock.now(), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _append_rows(ports: LandingPorts, team: Team, rows: list[dict]) -> None:
    folder = team.root / "results"
    try:
        ports.files.ensure_folder(folder)
        lines = "".join(json.dumps(row) + "\n" for row in rows)
        ports.files.append(folder / "policy-shadow.jsonl", lines, locked=True)
    except OSError as error:
        ports.emit(f"NOTE: policy-shadow row not written: {error}", file=ports.stderr())
