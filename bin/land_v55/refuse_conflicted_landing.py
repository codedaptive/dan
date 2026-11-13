from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def refuse_conflicted_landing(team: Team, change_id: str, zone: str, landing: codeteam_jj.Landing) -> None:
    """The conflicted merge did not move integration (it stays where integration_onto_base put it): the zone's
    coordinator gets the squash back with its conflicted paths; exit 2."""
    team.notify(host.zone_coordinator(team, zone), "REQUEST",
                f"{change_id} conflicted on {team.integration}: {', '.join(landing.conflicts)}; the squash comes back "
                "with the same change ID to resolve and squash again")
    print(f"conflicted {change_id}: back to zone/{zone}")
    if landing.resolved:
        print(f"union-resolved: {', '.join(landing.resolved)}")
    for path in landing.conflicts:
        print(f"  {path}")
    host.sys.exit(host.CONFLICT)
