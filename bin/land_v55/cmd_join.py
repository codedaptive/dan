from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_join(team, a):
    """Bring a request folder's last committed change onto its zone (SPEC v5.5 §5.2-5.3). Exit 0 joined; 3 rebased
    onto the moved zone, so the request's tests run again first; 2 conflicted. A landing set member's request
    (set_join, §17 step 3) exits 3 when it was rebased or its folder was not on a merge with each partner zone's
    newest commit, the folder now on that merge where G1 runs before it joins again, and 0 when G1 had passed on
    that merge and the zone moved to it. Every outcome saves the record with zone_boundary, the zone commit read under
    the ZIT lock, unless the record had already joined."""
    host.require_v55("join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        host.die(f"{a.wo} is not a request folder")
    cfg = host.jj_config(team)
    with host.jj_failures(f"join {a.wo}"):
        host.untrack_test_records(rec, cfg)
    dirty = host.uncommitted(rec, except_records=True)
    if dirty:
        host.die(f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (jj commit) first\n{dirty[:800]}")
    bookmark = rec["bookmark"]
    if "v55_set" in rec:
        result = host.set_join(team, rec, cfg)
        if result.status == "conflicted":
            _conflicted(f"conflicted {a.wo}: resolve, test, join again", result.conflicts)
        if result.status == "joined":
            print(f"joined {a.wo}: {bookmark}")
            return
        print(f"moved {a.wo}: run G1 on the merge with "
              f"{' '.join(f'zone/{p}' for p in rec['partners'])}, then join again")
        host.sys.exit(host.GATE)
    jj = host.codeteam_jj
    with host.jj_failures(f"join {a.wo}"), jj.zit_lock(team.repo, bookmark):
        # Under the lock the zone cannot move, so this is the commit the request is rebased onto or already sits on.
        # Once joined, the bookmark may be the request's own commit, so the recorded boundary is kept.
        if "joined" not in rec:
            rec["zone_boundary"] = jj._log(rec["tree"], bookmark, "commit_id", cfg, None)
        # `@-`: after `jj commit` the folder's `@` is an empty change on top of the request's work. The ZIT lock is
        # held here and is not re-entrant, so join is told not to take it again.
        result = jj.join(team.repo, rec["tree"], "@-", bookmark, config=cfg, lock=lambda _path: host.nullcontext())
    if result.status == "joined":
        rec["joined"] = host.now()
    team.save_wo(rec)
    if result.status == "joined":
        print(f"joined {a.wo}: {bookmark}")
        return
    if result.status == "moved" and not result.conflicts:
        print(f"moved {a.wo}: rebased onto {bookmark}; run the request's tests again, then join again")
        host.sys.exit(host.GATE)
    _conflicted(f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again"
                if result.status == "moved" else f"conflicted {a.wo}: resolve, test, join again", result.conflicts)


def _conflicted(heading: str, conflicts: dict) -> None:
    """Print the heading and each conflicted commit with its paths, then exit 2."""
    print(heading)
    for commit, paths in conflicts.items():
        print(f"  {commit} {', '.join(paths)}")
    host.sys.exit(host.CONFLICT)
