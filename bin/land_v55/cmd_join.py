from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_join(team, a):
    """Bring a request folder's last committed change onto its zone (SPEC v5.5 §5.2-5.3). Exit 0 joined; 3 rebased
    onto the moved zone, so the request's tests run again first; 2 conflicted."""
    host.require_v55("join", team)
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        host.die(f"{a.wo} is not a request folder")
    dirty = host.uncommitted(rec)
    if dirty:
        host.die(f"join {a.wo}: uncommitted changes in {rec['tree']}; commit them (jj commit) first\n{dirty[:800]}")
    cfg = host.jj_config(team)
    bookmark = rec["bookmark"]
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
    print(f"moved {a.wo}: rebased onto {bookmark} with conflicts; resolve, test, join again" if result.status == "moved"
          else f"conflicted {a.wo}: resolve, test, join again")
    for commit, paths in result.conflicts.items():
        print(f"  {commit} {', '.join(paths)}")
    host.sys.exit(host.CONFLICT)
