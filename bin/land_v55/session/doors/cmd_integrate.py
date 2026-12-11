from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_integrate(t: Team, args):
    """Squash a settled set of features from exchange into one commit on integration."""
    host.refuse_if_landing(t, "integrate")
    team = host.load_team(t, write=True)
    iw, ew = host.tier_worktree(t, "integration"), host.tier_worktree(t, "exchange")
    host.require_clean(iw)
    feats = [host.check_feature(x) for x in args.features]
    recs = team.get("features", {})
    for x in feats:
        if x not in recs:
            host.sys.exit(f"unknown feature '{x}'")
        if recs[x]["state"] != "lanes":
            host.sys.exit(f"feature '{x}' is already on {recs[x]['state']}")
    host.require_ready(t, "integrate", feats, host.out(t.repo, "rev-parse", t.exchange))
    order = host.out(t.repo, "rev-list", "--reverse", f"{t.integration}..{t.exchange}").split()
    # A feature's commits not yet taken: an earlier --picks integrate may have taken some (R-291).
    left = {x: [c for c in recs[x]["exchange"] if c not in set(recs[x].get("integrated", []))] for x in feats}
    wanted = {c for x in feats for c in left[x]}
    if args.picks:
        picks = host.read_picks(t, args.picks)
        stray = [p for p in picks if p not in wanted or p not in order]
        if stray:
            host.sys.exit(f"{len(stray)} pick(s) are not commits of {', '.join(feats)} still on {t.exchange} "
                     f"beyond {t.integration}: {' '.join(p[:10] for p in stray[:10])}"
                     f"{' ...' if len(stray) > 10 else ''}")
        empty = [x for x in feats if not set(left[x]) & set(picks)]
        if empty:
            host.sys.exit(f"no picks for {', '.join(empty)}; leave it out of this set")
        wanted = set(picks)
    commits = [c for c in order if c in wanted]
    if not commits:
        host.sys.exit("none of these features' commits are on exchange beyond integration")
    taken = {x: [c for c in left[x] if c in wanted] for x in feats}
    held = {x: [c for c in left[x] if c not in wanted] for x in feats}
    partial = [x for x in feats if held[x]]
    old = host.out(iw, "rev-parse", "HEAD")
    for c in commits:
        r = host.git(iw, "cherry-pick", "--no-commit", c, check=False)
        if r.returncode:
            files = host.out(iw, "diff", "--name-only", "--diff-filter=U")
            host.git(iw, "cherry-pick", "--abort", check=False)
            host.git(iw, "reset", "-q", "--hard", old)
            host.sys.exit(f"commit {c[:10]} does not apply on {t.integration}.\n"
                     f"Conflicts: {files or r.stderr.strip()}\n{t.integration} was left as it was.")
    lines = "\n".join(host.out(t.repo, "log", "-1", "--format=%h %s", c) for c in commits)
    msg = f"{args.message}\n\nFeatures: {', '.join(feats)}\nSquashes:\n{lines}"
    if partial:
        later = "\n".join(host.out(t.repo, "log", "-1", "--format=%h %s", c) for x in partial for c in held[x])
        msg += f"\nPartly integrated: {', '.join(partial)}\nHeld back for a later set:\n{later}"
    r = host.git(iw, "commit", "-q", "--allow-empty", "-m", msg, check=False)
    if r.returncode:
        host.git(iw, "reset", "-q", "--hard", old)
        host.sys.exit(f"commit on {t.integration} failed:\n{r.stderr.strip()}")
    new = host.out(iw, "rev-parse", "HEAD")
    team["last_integrate"] = {"before": old, "commit": new, "features": feats, "taken": taken}
    for x in feats:
        if held[x]:
            # Stays on exchange with the rest still to come; its next set takes only those.
            recs[x]["integrated"] = [*recs[x].get("integrated", []), *taken[x]]
        else:
            recs[x]["state"] = t.integration
            recs[x].pop("integrated", None)
    host.save_json(t.team_file, team)
    down = host.merge_into(t, ew, t.integration)
    host.backup(t, t.integration, t.exchange)
    host.post(t, t.general, t.builder or t.orc_name(), "PUSHED", host.tier_recipient(t),
         f"{t.integration} {new[:10]} features {', '.join(feats)}: {args.message}"
         + (f" (partly: {', '.join(f'{x}, {len(held[x])} held back' for x in partial)})" if partial else "")
         + ("" if down else f" ({t.exchange} did not take it: conflicts)"))
    print(f"integrated {', '.join(feats)} as {new[:10]} on {t.integration}")
