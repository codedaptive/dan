from __future__ import annotations

import dan.landing.folders.squash_keys as folders_squash_keys
import dan.landing.landing.integration as landing_integration
from dan.landing.folders.guards import integration_builder
from dan.landing.shared.commands import die
from dan.landing.shared.tool_made import tool_made
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def v55_zones(team: Team) -> list[str]:
    """The zones a v5.5 landing knows: the manifest's, then orc unless the manifest names it (SPEC v5.5 §2: orc is a
    zone whose folder is the whole repository)."""
    return [*team.zones, *([] if "orc" in team.zones else ["orc"])]


def zone_for_squash(ports: LandingPorts, team: Team, change_id: str, what: str) -> str:
    """The first of squash_keys whose squash out is change_id; else die (exit 5) with
    `<what>: no zone's squash record holds <change_id>`."""
    keys = folders_squash_keys.squash_keys(ports, team)
    zone = next((key for key in keys if landing_integration.zone_squash(ports, team, key) == change_id), None)
    if zone is None:
        die(ports, f"{what}: no zone's squash record holds {change_id}")
    return zone


def zone_coordinator(team: Team, zone: str) -> str:
    """The session that gets a zone's mail: the orchestrator for orc and for a `docs:<request>` key (the docs seat
    works as orc), Coord-<zone> for every other zone."""
    return team.c("orchestrator", "orc") if zone == "orc" or zone.startswith("docs:") else f"Coord-{zone}"


def v54_orc_refusal(ports: LandingPorts, team: Team, wos: list[str]) -> str | None:
    """Under [land] v55 the git landing of an orc work order a person cut is refused: the refusal for the first such
    work order in wos, else None. The tool's own cuts (docs stamps, reverts) and the
    migration's (migrated) stay on the git landing."""
    if getattr(team, "v55", None) is not True:  # a Team always sets v55; a test's stand-in team may not
        return None
    for wo in wos:
        if not ports.files.exists(team.wo_file(wo)):
            continue
        rec = team.wo(wo)
        if (
            "workspace" not in rec
            and rec.get("zone") == "orc"
            and not tool_made(rec.get("made_by"))
            and "migrated" not in rec
        ):
            integrator = integration_builder(team)
            name = "the integrator" if integrator is None else f"the integrator ({integrator})"
            return (
                f"{wo}: under [land] v55 orc's work lands as zone orc, not by the git landing: wo-cut orc <name> "
                '--goal "<goal>" --done "<done>", '
                "ccwuji save, join <name>, zit orc, squash orc, approve <change> <commit>; then "
                f"{name} runs land-change <change> and land-verdict <change> pass|fail (SPEC v5.5 §2)"
            )
    return None
