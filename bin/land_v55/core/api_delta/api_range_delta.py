# api_range_delta: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def api_range_delta(team: Team, zone: str, prev: str, landed: str) -> dict:
    """api_delta's {"removed", "changed", "added"} for the zone over the commits prev..landed in team.repo, for a
    landing with no work-order tree (a v5.5 squash at G8). With no tree there is no index to ask, so a declaration
    exists when `git grep` finds it in the zone's folders at landed, and the base has it when it is found at prev."""
    zone_dirs = team.zones.get(zone, ["."])

    def declared(revision, kind, name):
        return git(team.repo, "grep", "-q", "-E", _decl_pattern(kind, name), revision, "--", *zone_dirs,
                   check=False).returncode == 0
    return api_classify(team, zone, out(team.repo, "diff", "-U0", prev, landed),
                        lambda k, n: declared(landed, k, n), lambda k, n: declared(prev, k, n))
