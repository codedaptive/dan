from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_would_merge(team, a):
    """Try the commit a.change resolves to onto integration in a throwaway merge and report its conflicts; integration
    never moves (SPEC v5.5 §7.3). A change that does not resolve exits 1. The lines printed name a.change as given. Exit 0 clean, 2 conflicted. A team with a zone in a landing set exits 2 through zone_set
    (landing sets on ccwuji come with wave B, after the switch)."""
    host.require_v55("would-merge", team)
    cfg = host.jj_config(team)
    with host.jj_failures(f"would-merge {a.change}"):
        commit = host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)[1]
        for zone in host.v55_zones(team):
            host.zone_set(team, zone)
        check = host.codeteam_jj.would_merge(team.repo, team.integration, commit, f"would-merge check {a.change}",
                                             config=cfg)
    if check.clean:
        print(f"would-merge {a.change}: clean")
        return
    print(f"would-merge {a.change}: conflicted")
    for path in check.paths:
        print(f"  {path}")
    host.sys.exit(host.CONFLICT)
