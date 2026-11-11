from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_would_merge(team, a):
    """Try the change onto integration in a throwaway merge and report its conflicts; integration never moves
    (SPEC v5.5 §7.3). Exit 0 clean, 2 conflicted."""
    host.require_v55("would-merge", team)
    cfg = host.jj_config(team)
    with host.jj_failures(f"would-merge {a.change}"):
        check = host.codeteam_jj.would_merge(team.repo, team.integration, a.change, f"would-merge check {a.change}",
                                        config=cfg)
    if check.clean:
        print(f"would-merge {a.change}: clean")
        return
    print(f"would-merge {a.change}: conflicted")
    for path in check.paths:
        print(f"  {path}")
    host.sys.exit(host.CONFLICT)
