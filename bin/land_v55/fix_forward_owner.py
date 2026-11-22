from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fix_forward_owner(team: Team, path: str) -> str:
    """The zone that fixes forward what is found at path: the zone whose longest owned entry holds it (owning_zone,
    in_scope; "." and "" count 0), or "orc" when no entry holds it. When two or more zones tie at that length, the
    zone the team's test owner map gives the path (mapped_test_owner), else "orc".

    owning_zone keeps the first zone at the longest length, so asking it over the zones in reverse order too finds a
    tie: the answers differ exactly when distinct zones tie. The map is asked with the path's file stem ("test_x" for
    tests/test_x.py), or with the path as given when the stem has a "." (lab/check.test.ts), so mapped_test_owner's
    dotted-name rule cannot match the stem's last part."""
    first = host.owning_zone(team.zones, path, host.in_scope)
    if first == host.owning_zone(dict(reversed(team.zones.items())), path, host.in_scope):
        return first or "orc"
    stem = host.Path(path).stem
    return host.mapped_test_owner(team, path if "." in stem else stem) or "orc"
