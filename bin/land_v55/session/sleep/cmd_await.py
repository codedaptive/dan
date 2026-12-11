from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_await(t: Team, args):
    """Record that a lane waits for a feature; push-up of that feature sends
    the lane a NOTE, and the nudge wakes it."""
    team = host.load_team(t)
    if args.lane not in team["lanes"]:
        host.sys.exit(f"unknown lane '{args.lane}'")
    f = host.check_feature(args.feature)
    p = host.await_file(t, args.lane)
    have = set(p.read_text().split()) if p.exists() else set()
    have.add(f)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(sorted(have)) + "\n")
    print(f"{args.lane} waits for feature {f}; you are told when it is pushed")
