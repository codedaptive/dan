import json
from datetime import UTC, datetime
from hashlib import sha256

from dan.landing.records.superseded_result import superseded_result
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
    supersedes: str | None = None,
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
    if supersedes is None:
        supersedes = superseded_result(ports, team, scope, name, replaces)
    if supersedes is not None:
        fields["supersedes"] = supersedes
    digest = sha256(json.dumps([fields, ports.clock.now_ns()]).encode()).hexdigest()
    result_id = f"{name}-{digest[:12]}"
    path = team.root / "results" / f"{scope}.jsonl"
    ports.files.ensure_folder(path.parent)
    ports.files.append(path, json.dumps({"id": result_id, **fields}) + "\n", locked=True)
    return result_id
