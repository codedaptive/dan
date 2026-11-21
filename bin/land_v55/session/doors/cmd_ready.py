from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_ready(t: Team, args):
    team = host.load_team(t)
    if t.lab:
        host.sys.exit("lab teams have no integrate or promote step")
    who = t.display(args.name) if args.name == "orc" else args.name
    if who not in host.deciders(t):
        host.sys.exit(f"READY comes from {', '.join(host.deciders(t))}")
    feats = [host.check_feature(x) for x in args.features]
    unknown = [x for x in feats if x not in team.get("features", {})]
    if unknown:
        host.sys.exit(f"unknown features: {', '.join(unknown)}")
    tip = host.out(t.repo, "rev-parse", host.step_source(t, args.step))
    print(host.post(t, t.general, who, "READY", host.ready_recipients(t, who), host.ready_text(args.step, feats, tip)), end="")
