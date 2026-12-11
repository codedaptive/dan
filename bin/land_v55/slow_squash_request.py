from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def slow_squash_request(team: Team, entry: dict) -> str:
    """The REQUEST that routes a slow-tests follow-up opened at a zone's ZITs (G4, R-35) or a landing's G7 to its zone
    as a work order, to land in the zone's next squash with --fixes; the publish of that squash closes the follow-up."""
    source = entry["from"]
    return (f"SLOW TESTS FOLLOW-UP {entry['id']} | zone {entry['zone']} | ran in {source['wo']} at {source['stage']}, "
            f"commit {source['commit'][:10]} | tests ran {entry['total_s'] / 60:.1f} min of run time (R-35 limit 15) "
            f"| slowest: {host.slowest_steps(entry['steps'])}. Route it as a work order: find why these tests take "
            "that long and write it up in a report; the team's designer reviews it and takes it to Bob if it needs a "
            f"rule change. Land it in the zone's next squash, codeteam-land {team.manifest} squash {entry['zone']} "
            f"--fixes {entry['id']}, whose publish closes the follow-up. Nothing is held.")
