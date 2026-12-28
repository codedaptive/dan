import json
from collections.abc import Callable
from datetime import UTC, datetime

from dan.landing.records.lines import read_rows
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.promotion.policy import policy


def policy_shadow(
    ports: LandingPorts, team: Team, transition: str, parent: str, revision: str, scope: str
) -> Callable[[bool | None], None]:
    """Evaluate now, beside today's decision, which still decides. The returned record(today) appends a
    policy-shadow row when the two differ or on a PolicyFault. today None means there is nothing to compare: only a
    fault is written, with today null. A row that cannot be written is a NOTE, never a stop."""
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
        if eligible is not None and (today is None or eligible == bool(today)):
            return
        row = {"transition": transition, "revision": revision, "scope": scope, "today": None if today is None else bool(today),
               "evaluate": eligible, "reasons": reasons,
               "at": datetime.fromtimestamp(ports.clock.now(), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
        try:
            ports.files.ensure_folder(folder)
            ports.files.append(folder / "policy-shadow.jsonl", json.dumps(row) + "\n", locked=True)
        except OSError as error:
            ports.emit(f"NOTE: policy-shadow row not written: {error}", file=ports.stderr())

    return record
