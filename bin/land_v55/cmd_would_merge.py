from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_would_merge(team, a):
    """Try the commit a.change resolves to onto integration in a throwaway merge and report its conflicts; integration
    never moves (SPEC v5.5 §7.3). A change that does not resolve exits 1. The lines printed name a.change as given.
    When that commit is the squash out of a landing set member's zone, the merge also takes each other member zone's
    squash out, in set order, since the members land together (§17 step 5, `ccwuji would-merge <squash> --with
    <partner squash>...`); a member zone with none is named on a line and left out. Exit 0 clean, 2 conflicted."""
    host.require_v55("would-merge", team)
    with host.jj_failures(f"would-merge {a.change}"):
        commit = host.codeteam_jj.resolve_revision(team.repo, a.change)[1]
        check = host.codeteam_jj.would_merge(team.repo, team.integration, commit, f"would-merge check {a.change}",
                                             partners=_partner_squashes(team, a.change, commit))
    if check.clean:
        print(f"would-merge {a.change}: clean")
        return
    print(f"would-merge {a.change}: conflicted")
    for path in check.paths:
        print(f"  {path}")
    host.sys.exit(host.CONFLICT)


def _partner_squashes(team: Team, change: str, commit: str) -> list[str]:
    """The other member zones' squash out commits, in set order, when commit is the squash out of a zone in a landing
    set (zone_squash_commit); none otherwise. Only zones in a set are asked, so a team with no set reads no squash
    here. change names the squash in the lines printed."""
    for zone in host.v55_zones(team):
        held = host.landing_set(team, zone)
        if held is None or host.zone_squash_commit(team, zone) != commit:
            continue
        squashes = []
        for partner in held["zones"]:
            if partner == zone:
                continue
            if (squash := host.zone_squash_commit(team, partner)) is None:
                print(f"would-merge {change}: zone {partner} has no squash out; checked without it")
            else:
                squashes.append(squash)
        return squashes
    return []
