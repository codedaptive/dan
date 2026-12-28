import json
from collections.abc import Callable
from datetime import UTC, datetime

from dan.landing.records.lines import read_rows
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.promotion.policy import policy


def policy_shadow(
    ports: LandingPorts, team: Team, transition: str, parent: str, revision: str, scope: str, site: str
) -> Callable[[bool | None], None]:
    folder = team.root / "results"
    try:
        try:
            results = read_rows(ports.files, folder / f"{scope}.jsonl", missing_ok=True)
        except (OSError, ValueError) as error:
            raise PolicyFault("bad-results", str(error)) from error
        try:
            answer = ports.promotion.evaluate(
                transition, parent, revision, scope, policy(team.integration, team.m.get("base", "main")), results
            )
        except OSError as error:
            raise PolicyFault("io-error", str(error)) from error
        eligible = answer.eligible
        reasons = {"missing": answer.missing, "failed": answer.failed, "held": answer.held, "stale": answer.stale,
                   "alternatives": answer.reasons}
    except PolicyFault as fault:
        eligible, reasons = None, {"fault": fault.outcome, "detail": fault.detail}

    def record(today: bool | None) -> None:
        agreed = None if eligible is None or today is None else eligible == bool(today)
        at = datetime.fromtimestamp(ports.clock.now(), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = []
        if eligible is None or agreed is False:
            rows.append({"transition": transition, "revision": revision, "scope": scope,
                         "today": None if today is None else bool(today), "evaluate": eligible, "reasons": reasons,
                         "at": at})
        rows.append({"kind": "run", "site": site, "transition": transition, "revision": revision, "scope": scope,
                     "at": at, "agreed": agreed})
        try:
            ports.files.ensure_folder(folder)
            lines = "".join(json.dumps(row) + "\n" for row in rows)
            ports.files.append(folder / "policy-shadow.jsonl", lines, locked=True)
        except OSError as error:
            ports.emit(f"NOTE: policy-shadow row not written: {error}", file=ports.stderr())

    return record
