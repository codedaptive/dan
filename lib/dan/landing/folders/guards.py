from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager

from dan.landing.land_files import LANDING_FILE
from dan.landing.shared.commands import die
from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.model.errors import JjError
from dan.paths.env_name import env_name
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def refuse_request_folder(ports: LandingPorts, rec: dict, what: str) -> None:
    """Refuse a git step on a v5.5 request folder: it has no branch of its own."""
    if "workspace" in rec:
        die(ports, f"{rec['wo']} is a v5.5 request folder: {what}")


def require_v55(ports: LandingPorts, command: str, team: Team) -> None:
    if not team.v55:
        die(ports, f"{command} needs [land] v55")


def integration_builder(team: Team) -> str | None:
    """The integrator's session name: the name of the manifest's [[assistants]] entry whose agent is
    integration-builder, else None."""
    return next((assistant.get("name") for assistant in team.m.get("assistants") or []
                 if assistant.get("agent") == "integration-builder"), None)


def require_seat(ports: LandingPorts, team: Team, what: str, *, batch: bool = False) -> None:
    """Refuse `what` (exit 5, one line naming the integrator) unless the session running it may land. A run with no
    CCDAN_SESSION (the landing runners, tests) and the integrator's session (integration_builder) may run every
    gated command. The orchestrator (zone_coordinator's for orc) may run land-change's batch form (batch) while a
    landing waits in LANDING_FILE with no live g7-run marker (SPEC v5.5 §8 "Adding to a landed batch"). Every other
    session is refused. A command another seat may run gets its grant here, beside the orchestrator's."""
    me = ports.env.get(env_name("CODETEAM_SESSION"))
    if not me:
        return
    integrator = integration_builder(team)
    if me == integrator:
        return
    hint = ""
    if what == "land-change" and me == ports.zone_coordinator(team, "orc"):
        waiting = team.dir / LANDING_FILE
        if batch and is_file(waiting, ports=ports):
            rec = without_dead_g7(ports, json.loads(ports.files.read_text(waiting)))
            if "g7_started" not in rec:
                return
        hint = "; the orchestrator may only add to a waiting landing with land-change --all before its G7 starts"
    name = "the integrator" if integrator is None else f"the integrator ({integrator})"
    die(ports, f"{what}: only {name} lands and gives verdicts; {me} may not{hint}")


@contextmanager
def jj_failures(ports: LandingPorts, what: str) -> Iterator[None]:
    """A library refusal or a failed git or ccwuji call as `<what>: <error>` on stderr, exit 1; when the command exits
    non-zero, the error ends with its own stderr, which may run to several lines."""
    try:
        yield
    except (JjError, ValueError) as e:
        die(ports, f"{what}: {e}", 1)
