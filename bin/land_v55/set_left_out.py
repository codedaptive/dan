from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def set_left_out(team: Team, name: str, why: tuple[str, str], change_id: str, zone: str) -> None:
    """A member of landing set `name` kept off integration by another member (`why`: "skipped" or "conflicted", and
    that member's change ID; SPEC v5.5 §17 step 6). Skipped: a "held" line, since the set waits whole for the next
    batch and nobody is told. Conflicted: the member's zone coordinator is told it comes back with its set, and a line
    says so."""
    if why[0] == "skipped":
        print(f"held {change_id}: {why[1]} was skipped; set {name} waits for the next batch")
        return
    team.notify(host.zone_coordinator(team, zone), "REQUEST",
                f"{change_id} comes back with its set {name}: {why[1]} conflicted on {team.integration}; the set "
                f"lands again whole once {why[1]} is squashed and approved again")
    print(f"back with set {name}: {change_id} back to zone/{zone}")
