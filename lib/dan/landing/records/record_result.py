import json
from datetime import UTC, datetime
from hashlib import sha256

from dan.landing.records.result_at import result_at
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_result(
    ports: LandingPorts,
    team: Team,
    name: str,
    outcome: str,
    revision: str,
    scope: str,
    actor: str,
    evidence: list[str],
    replaces: tuple[str | None, ...] = (),
) -> str:
    fields = {
        "name": name,
        "outcome": outcome,
        "revision": revision,
        "scope": scope,
        "at": datetime.fromtimestamp(ports.clock.now(), UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "actor": actor,
        "evidence": evidence,
    }
    for previous in replaces:
        if prior := result_at(ports, team, scope, name, previous):
            fields["supersedes"] = prior["id"]
            break
    digest = sha256(json.dumps([fields, ports.clock.now_ns()]).encode()).hexdigest()
    result_id = f"{name}-{digest[:12]}"
    path = team.root / "results" / f"{scope}.jsonl"
    ports.files.ensure_folder(path.parent)
    ports.files.append(path, json.dumps({"id": result_id, **fields}) + "\n", locked=True)
    return result_id
