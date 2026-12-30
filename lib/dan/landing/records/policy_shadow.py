from collections.abc import Callable, Sequence

from dan.landing.records.append_shadow_rows import append_shadow_rows
from dan.landing.records.lines import read_rows
from dan.model.policy_fault import PolicyFault
from dan.model.promotion import Evaluation
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.promotion.policy import policy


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
        rows = []
        if eligible is None or agreed is False:
            rows.append({"transition": transition, "revision": revision, "scope": scope,
                         "today": None if today is None else bool(today), "evaluate": eligible, "reasons": reasons,
                         "at": None})
        rows.append({"kind": "run", "site": site, "transition": transition, "revision": revision, "scope": scope,
                     "at": None, "agreed": agreed})
        append_shadow_rows(ports, team, rows)

    return record


def _evaluate_orders(
    ports: LandingPorts, team: Team, transition: str, parent: str, revision: str, scope: str, results: list[dict],
    orders: Sequence[str],
) -> Evaluation:
    rules = policy(team.integration, team.m.get("base", "main"))
    answers, faults = [], []
    store = getattr(ports, "promotion_store", None) if orders else None
    named = {} if store is None else {"store": store}
    for order in orders or (None,):
        try:
            answers.append(
                ports.promotion.evaluate(transition, parent, revision, scope, rules, results, order=order, **named))
        except PolicyFault as fault:
            faults.append(fault)
        except OSError as error:
            faults.append(PolicyFault("io-error", str(error)))
    if faults:
        raise faults[0]
    return next((each for each in answers if not each.eligible), answers[0])
