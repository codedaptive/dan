from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_would_merge(team, a):
    """Try the commit a.change resolves to onto integration in a throwaway merge and report its conflicts; integration
    never moves (SPEC v5.5 §7.3). The resolved commit's change is read again for its one visible commit, which is
    merged (a commit a rewrite has hidden would be revived); a change with no visible commit or more than one is a jj
    failure (exit 1). The lines printed name a.change as given. When that commit is the squash
    out of a landing set member's zone, the merge also takes each partner zone's squash out, in set order, since the
    members land together (SPEC v5.5 §17); a partner with none is named and left out. Exit 0 clean, 2 conflicted. Under
    history "ccwuji" a zone in a landing set exits 2 through zone_set (landing sets on ccwuji come with wave B, after
    the switch)."""
    host.require_v55("would-merge", team)
    cfg = host.jj_config(team)
    with host.jj_failures(f"would-merge {a.change}"):
        commit = host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)[1]
        commit = host.current_commits(team.repo, [commit], cfg)[0]
        partners = _partner_squashes(team, a.change, commit, cfg)
        if partners is None:
            check = host.codeteam_jj.would_merge(team.repo, team.integration, commit,
                                                 f"would-merge check {a.change}", config=cfg)
        else:
            check = _set_merge(team, a.change, commit, partners, cfg)
    if check.clean:
        print(f"would-merge {a.change}: clean")
        return
    print(f"would-merge {a.change}: conflicted")
    for path in check.paths:
        print(f"  {path}")
    host.sys.exit(host.CONFLICT)


def _partner_squashes(team: Team, change: str, commit: str, cfg: Path) -> list[str] | None:
    """The partner zones' squash outs, in set order, when commit is the squash out of a zone in a landing set
    (zone_squash_commit); None otherwise. Only zones in a set are asked, not every zone as zone_at_commit asks: a team
    with no set runs no squash_out here. Under history "ccwuji" zone_set exits 2 for a zone in a set. change names the
    squash in the lines printed."""
    zones = [zone for zone in host.v55_zones(team) if host.zone_set(team, zone)]
    if not zones:
        return None
    zone = next((zone for zone in zones if host.zone_squash_commit(team, zone, cfg) == commit), None)
    if zone is None:
        return None
    squashes = []
    for partner in host.zone_set(team, zone)["partners"]:
        squash = host.zone_squash(team, partner, cfg)
        if squash is None:
            print(f"would-merge {change}: zone/{partner} has no squash out; checked without it")
        else:
            squashes.append(squash)
    return squashes


def _set_merge(team: Team, change: str, commit: str, partners: list[str], cfg: Path):
    """codeteam_jj.would_merge's throwaway merge of commit with the partner squashes as further parents (change names
    it in the description): its conflict state and paths, read the same way; the merge is abandoned whatever happens.
    A state other than clean is read as conflicted, and jj resolve --list then fails on a clean commit, so an
    unreadable state is a jj failure."""
    jj = host.codeteam_jj
    merge = jj._created(jj._jj(["new", team.integration, commit, *partners, "--no-edit", "-m",
                                f"would-merge check {change}"], team.repo, cfg, None))
    try:
        clean = jj._log(team.repo, merge, 'if(conflict, "conflicted", "clean") ++ "\\n"', cfg, None).strip() == "clean"
        return jj.MergeCheck(clean, () if clean else jj._conflicted_paths(team.repo, merge, cfg, None))
    finally:
        jj._jj(["abandon", merge], team.repo, cfg, None)
