from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_push_up(t: Team, args):
    """Squash the lane's work for one feature into one commit on exchange (lab: base).
    First the walls check: a lane that changes a path outside its walls is refused
    whole, --untested or not, with each path and its owner, before anything is written or posted."""
    host.refuse_if_landing(t, "push-up")
    team = host.load_team(t, write=True)
    f = host.check_feature(args.feature)
    wt = host.lane_worktree(t, team, args.lane)
    host.require_clean(wt)
    tgt = t.target
    if host.out(wt, "rev-list", "--count", f"{tgt}..HEAD") == "0":
        host.sys.exit(f"nothing to push: the lane has no commits beyond {tgt}")
    refused = host.walls_refusals(t.team_file, team["lanes"], args.lane, host.changed_paths(wt, tgt),
                             manifest=t.manifest)
    if refused:
        from dan.paths import walls as lane_walls
        orc = t.orc_name()
        lines = [f"  {p}: {f'orchestrator ({orc})' if o == lane_walls.ORCHESTRATOR else o}" for p, o in refused]
        host.sys.exit("\n".join([f"push-up refused: lane {args.lane} changes paths outside its walls (ruling R-3):", *lines,
                            "Nothing was pushed. Take those changes off the lane (there is no override). A change another "
                            f"lane or the orchestrator owns goes to {orc} as one NOTE naming the files."]))
    if t.m.get("push_needs_record") and not args.untested:
        host.require_record(t, wt, args.lane)
    prior = team.get("features", {}).get(f)
    if prior and prior.get("state") != "lanes" and not t.lab:
        # CW2: a commit filed under a feature that has moved on is invisible to
        # integrate, register and promote, and sticks on exchange.
        host.sys.exit(f"feature {f} has moved on to {prior['state']}; push this work under a new feature name")
    rng = host.push_range(wt, tgt, args.lane)
    body = host.originals(wt, rng)
    untested = [f"Untested: {' '.join(args.untested.split())}"] if args.untested else []
    new = host.squash_onto(t, wt, tgt, host.squash_message(args.message, body, [f"Feature: {f}", f"Lane: {args.lane}", *untested,
                                                                       *host.carried_trailers(wt, rng)]))
    if new is None:
        host.sys.exit(f"{tgt} has moved since your last pull-down. Run:\n  {t.cmd('pull-down')} {args.lane}")
    host.git(wt, "merge", "--no-edit", "-q", tgt)      # same files: keeps the lane in step
    host.backup(t, t.prefix + args.lane, tgt)
    rec = host.feature_rec(team, f)
    if args.lane not in rec["lanes"]:
        rec["lanes"].append(args.lane)
    rec["exchange"].append(new)
    # The python3 and git the gate ran with are part of the record, so a Homebrew upgrade shows up as a
    # change in the record, not as a failure.
    rec.setdefault("tool_versions", []).append({"commit": new, "python3": host.tool_version("python3"),
                                                "git": host.tool_version("git")})
    if t.lab:
        rec["state"] = t.base
    host.save_json(t.team_file, team)
    sha = new[:10]
    host.post(t, t.lane_channel(args.lane), host.coord_name(args.lane), "PUSHED", t.orc_name(),
         f"{sha} feature {f}: {args.message}")
    host.post(t, t.general, host.coord_name(args.lane), "PUSHED", t.orc_name(),
         f"{args.lane} pushed feature {f} to {tgt} as {sha}; lanes waiting on it run pull-down")
    host.tell_waiting_lanes(t, team, f, host.coord_name(args.lane))
    if t.guard and t.guard in t.assistants and t.guard_per == "push":
        host.post(t, t.assistant_channel(t.guard), host.coord_name(args.lane), "REQUEST", t.guard,
             f"review {sha} on {t.exchange}: lane {args.lane}, feature {f}: {args.message}")
    # The pushed work is accepted on exchange: its request worktrees go now, not at the hourly sweep.
    host.subprocess.Popen([host.sys.executable, host.os.path.realpath(host.__file__), "sweep-accepted", str(t.manifest), "--lane", args.lane],
                     stdout=host.subprocess.DEVNULL, stderr=host.subprocess.DEVNULL, start_new_session=True)
    host.warm_exchange(t, args.lane)
    print(f"pushed feature {f} to {tgt} as {sha}")
