from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_register(t: Team, args):
    """Record exchange commits under a feature. With no commits, record every
    commit beyond integration that names its feature (a Feature: line, or
    "(feature NAME)" in the subject) and is not yet recorded."""
    team = host.load_team(t, write=True)
    recs = team.setdefault("features", {})
    have = {c for r in recs.values() for c in r["exchange"]}
    pending = host.out(t.repo, "rev-list", "--reverse", f"{t.integration}..{t.exchange}").split()
    if args.commits:
        if not args.feature:
            host.sys.exit("name the feature with -f")
        todo = []
        for c in args.commits:
            full = host.out(t.repo, "rev-parse", "--verify", f"{c}^{{commit}}")
            if full not in pending:
                host.sys.exit(f"{c} is not on {t.exchange} beyond {t.integration}")
            todo.append((full, host.check_feature(args.feature)))
    else:
        todo = []
        for c in pending:
            body = host.out(t.repo, "log", "-1", "--format=%B", c)
            m = host.FEATURE_TRAILER.search(body) or host.FEATURE_SUBJECT.search(body.splitlines()[0] if body else "")
            if m and host.FEATURE_RE.match(m.group(1)):
                todo.append((c, m.group(1)))
    done = []
    for c, f in todo:
        if c in have:
            continue
        rec = host.feature_rec(team, f)
        if rec["state"] != "lanes":
            host.sys.exit(f"feature '{f}' is already on {rec['state']}; give {c[:10]} a new feature name")
        body = host.out(t.repo, "log", "-1", "--format=%B", c)
        lm = host.LANE_TRAILER.search(body)
        who = args.lane or (lm.group(1) if lm else host.out(t.repo, "log", "-1", "--format=%an", c))
        if who not in rec["lanes"]:
            rec["lanes"].append(who)
        rec["exchange"].append(c)
        have.add(c)
        done.append(f"{c[:10]} {f}")
    host.save_json(t.team_file, team)
    if done:
        host.backup(t, t.exchange)
    print("\n".join(f"registered {d}" for d in done) if done else "nothing to register")
