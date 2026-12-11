from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def require_seat(team: Team, what: str, *, batch: bool = False) -> None:
    """Refuse `what` (exit 5, one line naming the integrator) unless the session running it may land. A run with no
    CODETEAM_SESSION (the landing runners, tests) and the integrator's session (integration_builder) may run every
    gated command. The orchestrator (zone_coordinator's for orc) may run land-change's batch form (batch) while a
    landing waits in LANDING_FILE and its G7 has not started (SPEC v5.5 §8 "Adding to a landed batch"). Every other
    session is refused. A command another seat may run gets its grant here, beside the orchestrator's."""
    me = host.os.environ.get("CODETEAM_SESSION")
    if not me:
        return
    integrator = host.integration_builder(team)
    if me == integrator:
        return
    hint = ""
    if what == "land-change" and me == host.zone_coordinator(team, "orc"):
        waiting = team.dir / host.LANDING_FILE
        if batch and waiting.is_file() and not host.json.loads(waiting.read_text()).get("g7_started"):
            return
        hint = "; the orchestrator may only add to a waiting landing with land-change --all before its G7 starts"
    name = "the integrator" if integrator is None else f"the integrator ({integrator})"
    host.die(f"{what}: only {name} lands and gives verdicts; {me} may not{hint}")
