from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_join(team, a):
    """Bring a request folder's last committed change onto its zone (SPEC v5.5 §5.2-5.3). Exit 0 joined; 3 rebased
    onto the moved zone, so the request's tests run again first; 2 conflicted. A landing set member's request
    (set_join, §17 step 3) joins onto the moved zone too, and its folder goes back on a merge with its partner zones,
    where G1 runs again."""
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
        conflicts = host.set_join(team, rec, cfg)
        if conflicts:
            _conflicted(f"conflicted {a.wo}: resolve, test, join again", conflicts)
        print(f"joined {a.wo}: {bookmark}; G1 runs again on the merge with "
              f"{' '.join(f'zone/{p}' for p in rec['partners'])}")
        return
    with host.jj_failures(f"join {a.wo}"):
        # `@-`: after `jj commit` the folder's `@` is an empty change on top of the request's work.
        result = host.codeteam_jj.join(team.repo, rec["tree"], "@-", bookmark, config=cfg)
    if result.status == "joined":
        rec["joined"] = host.now()
        team.save_wo(rec)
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
